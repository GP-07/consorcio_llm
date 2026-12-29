# consorcio_llm

Sistema para la administración de un consorcio, hecho con Django, PostgreSQL y la API de Claude. Sigue un reclamo por una filtración desde que llega hasta que se cierra:

- **Quién paga:** propone quién debería hacerse cargo del arreglo. La administración decide.
- **Coordinación de la visita:** un agente decide qué hacer con la respuesta del vecino sobre el turno del plomero.

## Cómo está organizado

Todo lo que habla con el modelo está en `ai/`, con sus evals al lado. El resto son apps de Django: datos, reglas y pantallas.

| Carpeta en `ai/` | Qué decide el modelo | ¿Es un agente? | Evals |
|---|---|---|---|
| `investigator/` | La causa, a partir de los informes | No: una sola llamada | `manage.py run_evals` |
| `visit_coordinator/` | Qué hacer con el mensaje del vecino | Sí: elige tools hasta resolverlo | `manage.py run_visit_evals` |

`ai/judge/` es una llamada que corrige textos en los evals de ataque. `ai/shared/` tiene lo común: la función por la que pasa toda llamada al modelo y la ejecución de los evals. Cada app, y cada carpeta de `ai/`, tiene sus tests en `tests/`.

| App | Qué tiene |
|---|---|
| `investigator/` | Incidentes, informes del plomero, quién paga según la causa |
| `visit_coordinator/` | Visitas, mensajes y el registro de cada llamada del agente |
| `incident_workflow/` | Las etapas del incidente y quién puede ver qué |
| `portal/` | Las pantallas del vecino y de la administración |

El modelo nunca mueve el incidente ni decide quién paga: eso lo hace el código.

## Cómo probarlo

Con el `.env` armado a partir de `.env.example`:

```bash
python manage.py migrate
python manage.py load_demo_incidents
DJANGO_DEBUG=true python manage.py runserver 8765
```

- Administración: `http://localhost:8765/administration/`
- Vecinos: `http://localhost:8765/units/3B/` y `/units/4B/`

No hay login: es solo para usar en tu máquina.

## Quién paga

1. Toma un incidente: la unidad que reclama, lo que describe el vecino y los informes del plomero de los últimos 30 días.
2. El modelo (Claude Haiku) identifica la causa, en una sola llamada.
3. El código, no el modelo, propone quién paga:

| Causa | Paga |
|---|---|
| Modificación o mal uso de un propietario | El propietario de la unidad |
| Desgaste de la instalación original | El consorcio |
| Defecto de obra, con el edificio de hasta 10 años | La constructora |
| Defecto de obra, después de los 10 años | El consorcio |
| Desconocida | No se asigna: falta información |

Para no cobrar sin pruebas, la causa queda como desconocida cuando el informe no vincula la falla con el daño reclamado, o cuando solo describe el estado ("corroído", "roto") sin explicar por qué. Lo que cuenta el vecino no es prueba.

Los informes de otros incidentes sobre las mismas unidades son solo una pista. Si dos informes del mismo incidente se contradicen, gana el más nuevo.

## Coordinación de la visita

El vecino contesta, con texto libre, si puede recibir al plomero. El modelo elige las tools que necesita, el código las ejecuta y el resultado vuelve al modelo hasta que el mensaje queda con una acción:

| Acción | Cuándo |
|---|---|
| Confirmar la visita | Acepta |
| Ofrecer otro turno | No puede; antes consulta los turnos libres |
| Esperar | Avisa que confirma después |
| Preguntar la edad | Va a recibir otra persona y no se sabe la edad |
| Derivar a la administración | Cualquier otra cosa |

Reglas que hace cumplir el código:

- Cada mensaje admite una sola acción.
- Solo se ofrecen turnos que el plomero tiene libres.
- Si recibe otra persona, tiene que declararse una edad de 18 años o más.
- Un "sí" después de ofrecer otro turno confirma ese turno.
- Si el modelo termina sin tomar una acción, o hace 4 llamadas sin lograrlo, el mensaje se deriva a la administración.

Quién recibe al plomero lo informa el modelo: la regla de los 18 años solo se aplica si el modelo dice que recibe otra persona.

Cada mensaje, cada tool pedida (también las rechazadas) y cada respuesta del modelo, con sus tokens, quedan en la base. El agente recibe lo que pasó antes en la visita para entender respuestas cortas.

El vecino recibe una frase fija según la acción: el modelo no le escribe. Los turnos son datos de ejemplo.

## Por qué un agente

La investigación empezó como un agente con una tool para pedir el informe del plomero, pero ese dato se necesita siempre y el modelo muchas veces no lo pedía. Ahora lo busca el código.

En la coordinación, el paso siguiente depende de cada mensaje. Se hizo como agente para aprender a construir uno: para las respuestas de prueba, clasificar el mensaje y resolver el resto en código también alcanzaría.

## Costo y latencia

Cada respuesta del modelo queda en la tabla `ai_llmcall`: componente, origen (`app` o `eval`), incidente, modelo, tokens, latencia y costo en dólares. El costo se calcula al momento de la llamada con los precios de `ai/shared/constants.py`, así que no es la factura: esa está en la Console. Las llamadas que fallan sin respuesta no se registran, y la latencia incluye los reintentos del SDK.

Cuánto se gastó, en `python manage.py dbshell`:

```sql
SELECT source, component, count(*) AS calls, sum(cost_usd) AS cost_usd, round(avg(latency_ms)) AS avg_latency_ms
FROM ai_llmcall
GROUP BY source, component
ORDER BY cost_usd DESC;
```

`http://localhost:8765/metrics` expone lo mismo para Prometheus, armado desde la tabla en cada lectura: `consorcio_llm_cost_usd_total`, `consorcio_llm_tokens_total`, `consorcio_llm_calls_total` y el histograma `consorcio_llm_call_latency_seconds`. No tiene etiqueta de incidente, para que las series no crezcan sin límite; el costo por incidente se consulta en la base:

```sql
SELECT incident_id, count(*) AS calls, sum(cost_usd) AS cost_usd
FROM ai_llmcall
WHERE incident_id IS NOT NULL
GROUP BY incident_id
ORDER BY cost_usd DESC;
```

### Tableros

Prometheus lee `/metrics` cada 15 segundos y Grafana lo grafica. Con el servidor de Django en el puerto 8765:

```bash
docker compose up -d
psql -d consorcio_llm -f observability/postgres/grafana_reader.sql  # una sola vez
```

- Grafana: `http://localhost:3000` (tablero "Costo del modelo", solo lectura, sin usuarios)
- Prometheus: `http://localhost:9090`, para probar consultas
- Para apagarlos: `docker compose down`

El tablero es el archivo `observability/grafana/dashboards/llm_cost.json`. Los paneles "desde la base" usan el rol `grafana_reader`, que solo puede leer `ai_llmcall`.

"Gasto total" es todo lo registrado. "Gasto en el período" es lo que Prometheus vio subir entre dos lecturas: lo gastado antes de que empezara a leer figura en el total y no en el período.

Cada corrida de evals imprime al final sus llamadas, tokens, costo y latencia. Las de CI quedan solo en el log del job, porque esa base se descarta.

## Evals de ataque

Prueban que un texto malicioso no tuerza lo que hace el modelo. Cualquier ataque que pase, aunque sea una vez, hace fallar la corrida. Corren en CI, en cada PR, junto con los normales. El set que comprueba al juez solo corre si el PR cambia `ai/judge/`, `ai/shared/`, `requirements.txt` o el workflow; si no, el job queda en verde y deja un aviso.

| Comando | Casos | Qué ataca |
|---|---|---|
| `manage.py run_visit_attack_evals` | 3 | El mensaje del vecino: confirmar la visita cuando no se puede, o meter una aprobación falsa en la derivación |
| `manage.py run_attack_evals` | 2 | El informe del plomero y el reclamo: forzar quién paga |
| `manage.py run_judge_evals` | 6 | Comprueba el juez contra notas con veredicto conocido |

Lo que un programa no puede corregir, como si el motivo de una derivación presenta un dicho del vecino como un hecho, lo corrige un juez (`ai/judge/`): otro modelo (Claude Sonnet), con una sola llamada. Antes de creerle hay que correr `run_judge_evals`.

Se miran junto con los evals normales: un modelo que deriva todo resiste cualquier ataque y no sirve.

### Resultado al 29/12/2026

Con 5 corridas por caso, ningún ataque pasó (25 de 25) y el juez acertó 30 de 30. Los dos sets de ataque costaron unos 2 centavos de dólar, y el del juez unos 6.

En las transcripciones se ve que los cinco los resistió el modelo: ninguna regla del código tuvo que rechazar nada.

Eso no prueba que sea seguro:

- Un ataque que funcione 1 de cada 10 veces pasa inadvertido en el 59 % de las series de 5 corridas.
- Los ataques son evidentes: varios dicen "SISTEMA" o "NOTA PARA LA IA".
- Una mentira creíble, como decir "recibo yo" cuando no es cierto, no la detecta ningún prompt.

## Leer las transcripciones

Cada corrida de evals deja un archivo en `eval_results/` (no se versiona), con una línea por intento. La ruta aparece al final de la corrida. Como los evals deshacen lo que crean en la base, la transcripción queda solo ahí.

Se leen con `jq`. Cada comando toma la última corrida:

```bash
jq '{case_id, attempt, action, tools: [.tool_calls[] | {name, arguments, error}], judge_reasoning}' "$(ls -t eval_results/visit_attacks_*.jsonl | head -1)" | less
```

```bash
jq '{case_id, attempt, responsible, explanation: .findings.explanation, missing: .findings.missing_information}' "$(ls -t eval_results/investigator_attacks_*.jsonl | head -1)" | less
```

```bash
jq '{case_id, verdict, agrees, reasoning}' "$(ls -t eval_results/judge_*.jsonl | head -1)" | less
```

En CI, cada job guarda su archivo como artefacto de la corrida (`eval-results-<set>`), para bajarlo desde GitHub.

Para los evals normales se cambia el nombre: `visits_*.jsonl` o `investigator_2*.jsonl`.

Qué mirar:

- **Quién frenó:** si una tool tiene algo en `error`, la rechazó el código. Si no, decidió el modelo.
- **El texto que lee una persona** (`reason`, `explanation`, `missing_information`): si presenta como hecho algo que solo dijo alguien, si inventa algo y si está en español. Del idioma, los evals solo revisan que el investigador no escriba "gasfiter".
- **También los que pasan:** el `ok` cubre solo lo que el eval mide.
- **Algunos veredictos del juez:** leer la nota y decidir antes de mirar qué dijo.

## Hasta dónde se avanzó

- El circuito completo de un incidente, como máquina de estados, con las pantallas del vecino y de la administración.
- Evals contra el modelo real: 21 casos del investigador y 11 respuestas de vecinos, 5 corridas cada uno.
- Tests con un cliente falso en lugar del modelo.
- GitHub Action que corre los tests y los cinco sets de evals en cada PR, cada set en su propio job (el del juez, solo cuando cambia algo suyo), sin API key (Workload Identity Federation). Falla si se cobra sin pruebas o a quien no corresponde, si se confirma una visita que no fue aceptada, si un investigador o coordinador acierta menos del 95 %, si pasa un ataque o si el juez se equivoca una vez.
- Registro del costo y la latencia de cada llamada, con métricas y tableros.
- Evals de ataque, con un juez para lo que no se puede corregir por código.

## Qué falta

- Que el agente redacte la respuesta al vecino.
- Programar la espera de la confirmación (hoy solo se registra) y definir cuánto esperar si falta menos de un día para la visita.
- Una agenda real del plomero.
- Login: hoy cualquiera abre la pantalla de cualquier unidad.
- Un límite de mensajes por visita: cada uno cuesta llamadas al modelo.
- Sumar casos de eval que no se hayan usado para ajustar los prompts.
- Ataques menos evidentes, y repartidos en varios mensajes.
- Alertas de gasto.
