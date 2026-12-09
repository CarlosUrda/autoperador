# Evidencia DP-004A

- Base cotejada antes de la entrega: 64b02fe4d40af8cf498a9ecdd5458571e71507cc, integración auditada del banco DP-003.
- Banco ejecutado con Python 3.14.4 en Linux. No se encontró python3.13 en el PATH de ese entorno; no se acredita esa versión ni Windows.
- python3 -B -m unittest discover -s prototipos/dp-004a -v → 19 pruebas iniciales, OK (0,013 s en la ejecución registrada). No es un benchmark.
- python3 -B prototipos/dp-004a/synthetic.py → una propuesta unique, ejecución inventado-a/ej-001, registro reg-01, inicio UTC 2032-04-03T22:01:00+00:00 y métrica cero explícita.
- Identidad reproducible de la propuesta de demostración: 9031841d8a6ef7110b2e17a0981ac7f164516df8cf493a300f338207fb84a300.
- Contrastes: datos ausentes frente a cero, orígenes distintos, repetición e inversión de orden, dos ejecuciones sobre un candidato, contradicción, fallo frente a coincidencia, adquisición incompleta/error, límite semiabierto, cambio de día y contrato inválido.
- Sin pruebas repetidas de DP-003, instalaciones, workflows, Windows, aplicaciones reales, hojas ni servicios externos en el banco.

## Subsanación DP004A-ID-01 (issue #9)

- Sobre el HEAD original 70b6ed7b19fa2461144d229bb23860c35956eb5d, la nueva regresión de rechazo falló en los cuatro casos (par, ambos extremos del intervalo y sustituto incrustado). Sobre la corrección pasa.
- Suite ampliada: 22/22 en Linux x86_64/Python 3.14.4. Además del rechazo, verifica texto vacío, espacios, caracteres suplementarios, preservación literal, idempotencia e identidad de la demo original.
- La demo conserva su proposal_id y su salida permanece idéntica con dos semillas de hash. No cambia la serialización ni la lógica de conciliación.
- El auditor reprodujo independientemente el HEAD anterior en Linux/Python 3.13.5. Esa verificación no se atribuye al HEAD corregido.
