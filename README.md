# consorcio_llm

Sistema para la administración de un consorcio, hecho con Django, PostgreSQL y la API de Claude. Hoy cubre una parte: ante una filtración, propone quién debería pagar el arreglo.

## Qué hace

1. Toma un incidente: la unidad que reclama, lo que describe el vecino y el último informe del plomero, si lo hay.
2. El modelo (Claude Haiku) identifica la causa a partir del informe.
3. El código, no el modelo, decide quién paga:

| Causa | Paga |
|---|---|
| Modificación o mal uso de un propietario | El propietario de la unidad |
| Desgaste de la instalación original | El consorcio |
| Defecto de obra, con el edificio de hasta 10 años | La constructora |
| Defecto de obra, después de los 10 años | El consorcio |
| Desconocida | No se asigna: falta información |

Para no cobrar sin pruebas, la causa queda como desconocida cuando el informe no vincula la falla con el daño reclamado, o cuando solo describe el estado ("corroído", "roto") sin explicar por qué. Lo que cuenta el vecino no es prueba.

El resultado es una propuesta que se imprime por consola. Todavía no hay interfaz, API ni paso de aprobación.

## Hacia un agente

Hoy es una sola llamada al modelo, así que no es un agente. La primera versión tenía un loop con una tool para pedir el informe del plomero, pero el modelo muchas veces no la llamaba. Como ese dato se necesita siempre, ahora lo busca el código.

La idea es que vuelva a ser un agente con decisiones que sí dependan de cada caso: qué consultar según lo que vaya encontrando. La opción candidata es que pueda revisar el historial de incidentes cuando el informe actual no alcanza.

## Hasta dónde se avanzó

- Investigación de un incidente con respuesta estructurada.
- Reglas de quién paga en el código, con tests.
- Evals contra el modelo real: 17 casos, 5 corridas cada uno. Última corrida local: 85 de 85.
- GitHub Action que corre tests y evals en cada PR, sin API key (Workload Identity Federation). Falla si se cobra sin pruebas o a quien no corresponde, o si acierta menos del 95 %.

## Qué falta

- Probar la GitHub Action en un primer PR.
- Sumar casos de eval que no se hayan usado para ajustar el prompt.
- Convertir la investigación en un agente.
- Armar el flujo completo del reclamo como una máquina de estados (Django y huey): visita del plomero, aprobación de la administración, reparación y cierre.
- Definir si dos informes distintos se pueden combinar para asignar un responsable.
- Probar mejor la resistencia a instrucciones inyectadas en el reclamo (prompt injection).
