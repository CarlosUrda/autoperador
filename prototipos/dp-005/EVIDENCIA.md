# Evidencia DP-005

- Base Git cotejada: c2e5493bd4b4465c728207e5433d6b928f478229, integración de DP-004E. Caso y oráculo de laboratorio autorizados para issue #18; los contratos DP-004 no se modifican.
- Linux x86_64/Python 3.14.4. Suite focal: 13/13, salida 0 (0,146 s en la ejecución registrada). No se repitieron bancos anteriores ni se afirma validación en Windows.
- Oráculos contrastados: éxito sólo como propuesta; fallo genéricamente conciliable pero retenido para revisión humana; en curso/incompleto/desconocido/warning; ausencia de cobertura y candidato; ambigüedad, contradicción y disputa que incluye un fallo; ID ocupado, vínculo previo exacto y revisión obsoleta; histórica incierta frente a recibo sintético confirmado; contrato inválido sin informe parcial.
- Los informes estructurado y legible coinciden en 144 permutaciones de un lote con duplicados. Se verifica ausencia frente a cero y la instantánea de destino permanece sin cambios. La salida JSON de ejemplo dio el mismo SHA-256 con dos semillas: c640c64107ecc55a9cea107e35de897a3c7a5e65ae38b8f8c3cef9c6a254f914.
- Sólo fixtures y resultados en memoria/stdout. Sin consultas a Data Protector, hojas, IA local, datos reales, cambios en almacenamiento ni despliegue. Los estados de recibo son ficticios, no evidencia de escritura.
