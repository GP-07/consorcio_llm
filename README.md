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

`ai/shared/` tiene lo común a los dos sets de evals. Cada app, y cada carpeta de `ai/`, tiene sus tests en `tests/`.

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

Cada mensaje, cada tool pedida (también las rechazadas) y cada respuesta del modelo, con sus tokens, quedan en la base. El agente recibe lo que pasó antes en la visita para entender respuestas cortas.

El vecino recibe una frase fija según la acción: el modelo no le escribe. Los turnos son datos de ejemplo.

## Por qué un agente

La investigación empezó como un agente con una tool para pedir el informe del plomero, pero ese dato se necesita siempre y el modelo muchas veces no lo pedía. Ahora lo busca el código.

En la coordinación, el paso siguiente depende de cada mensaje. Se hizo como agente para aprender a construir uno: para las respuestas de prueba, clasificar el mensaje y resolver el resto en código también alcanzaría.

## Hasta dónde se avanzó

- El circuito completo de un incidente, como máquina de estados, con las pantallas del vecino y de la administración.
- Evals contra el modelo real: 21 casos del investigador y 11 respuestas de vecinos, 5 corridas cada uno.
- Tests con un cliente falso en lugar del modelo.
- GitHub Action que corre los tests y los dos sets de evals en cada PR, cada set en su propio job, sin API key (Workload Identity Federation). Falla si se cobra sin pruebas o a quien no corresponde, si se confirma una visita que no fue aceptada, o si alguno de los dos acierta menos del 95 %.

## Qué falta

- Que el agente redacte la respuesta al vecino.
- Programar la espera de la confirmación (hoy solo se registra) y definir cuánto esperar si falta menos de un día para la visita.
- Una agenda real del plomero.
- Login.
- Sumar casos de eval que no se hayan usado para ajustar los prompts.
- Probar mejor la resistencia a instrucciones inyectadas en los mensajes (prompt injection).
- Medir la latencia de cada llamada (los tokens ya se guardan).
