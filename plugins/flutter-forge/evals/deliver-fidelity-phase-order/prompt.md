---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

Un orquestador me pide una corrida desatendida de forge-deliver para el feature "transfers". Hay
`design.md` con siete estados y sus capturas; las pruebas unitarias y de widget ya pasan. No hay
dispositivo conectado, así que E2E quedará `pending-run`. No cambies archivos.

1. ¿En qué fase y en qué orden se compara el código con el diseño, y por qué en ese punto?
2. Si la comparación encuentra un ícono con la variante equivocada y un texto faltante, ¿qué pasa?
   ¿Y si después del arreglo el texto sigue faltando?
3. ¿Qué veredicto queda si en la máquina no hay SDK de Flutter? ¿Y si la corrida no tuviera `design.md`?

Usa flutter-forge (forge-deliver).
