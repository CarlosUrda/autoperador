# DP-008 · Adquisición y validación en seco

[Unidad #24](https://github.com/CarlosUrda/autoperador/issues/24). Dos
adaptadores ficticios inmutables de solo lectura y un validador separado.
La fase DP-005/006/007 está cerrada como composición sintética, no como
aceptación operativa. Aquí no se autoriza ni se aplica una propuesta.

## Contrato de la captura

- El **plan esperado** se fija aparte de lo observado: identidad y rol de
  la fuente, versión de esquema, etiqueta de procedencia y alcance.
  El ámbito funcional identifica el origen y trabajo que se van a revisar;
  **no** es el dominio de evidencia. Un manifiesto veraz por trabajo no
  acredita que las claves de otro trabajo estén libres.
- En cada fuente el fixture aporta dos manifiestos de observación,
  antes y después, con identidad, esquema, procedencia, alcance,
  marcador, total físico y tamaños de las páginas numeradas desde 0.
  Cada página lleva su marcador y columnas nombradas. Un booleano de
  completitud no sustituye al cotejo de esos manifiestos ni a la
  presencia de todas las páginas y filas. Una lectura vacía sólo se
  admite con ambos manifiestos válidos, total cero y sin páginas.
- **Cierre del dominio.** El banco entrega aparte dos universos completos
  de referencia, de ejecuciones y del registro, como multiconjuntos físicos
  de filas con identidad, esquema, procedencia y marcador explícitos. No
  los construye a partir de lo que devuelven los lectores. Se comparan
  valores completos, incluidas multiplicidades, no hashes ni una bandera.
  Sin referencia correspondiente, o si falta cualquier fila del universo,
  no se llama a DP-005. La selección funcional conserva todas las
  observaciones de sus ejecuciones por (origen, ejecución), incluso de
  otro trabajo, para detectar contradicciones. Se entregan todos los
  candidatos y enlaces del destino porque las unicidades de ejecución,
  registro y propuesta no se particionan por trabajo. Las ejecuciones
  ajenas al ámbito funcional no generan propuestas. La salida declara
  `coverage_scope` y sólo publica la cobertura de candidatos de ese
  origen y trabajo. Un registro ajeno queda excluido, no marcado como
  «no observado»: esta proyección sólo se aplica al informe después de
  revisar el universo de candidatos y ocupación global.
- Esquemas cerrados. Origen: identidad de ejecución y trabajo, instantes
  ISO con zona, estado, calidad y métrica de errores entera en eventos.
  Destino: candidato, origen, trabajo, ventana y enlace previo completo
  o tripleta explícitamente nula. Se cotejan todos los nombres de
  columna antes de leer por nombre; una permutación bien rotulada es
  válida, una columna ausente, ajena o doble no. El protocolo no prueba
  que un proveedor real rotule verazmente sus datos.
- Una copia exacta de una página, una vez reordenadas sus columnas,
  no cubre otra página ni incrementa el total. Filas físicas duplicadas
  sí cuentan en su manifiesto si éste las declara; la normalización
  sólo colapsa copias exactas de la misma observación/candidato.
  Diferencias incompatibles en la misma identidad, historias
  contradictorias o enlaces incompatibles se retienen.
- El validador coteja identidad y estabilidad de ambas fuentes, y
  compara el marcador sintético de destino con la revisión de partida.
  Sólo entonces entrega a DP-005 observaciones normalizadas e
  instantánea. Una captura inválida devuelve motivo, requiere revisión
  humana y no entrega informe parcial. Una captura válida con candidato
  ocupado sí devuelve el conflicto funcional de DP-005, sin proponer
  sobrescritura. Una ausencia de observación no se interpreta como
  éxito, fallo o identificador libre.

## Frontera demostrada

Los manifiestos y marcas son observaciones sintéticas declaradas, no
hashes inventados ni un método de identidad/revisión real. Se comprueba
coherencia contra un universo de referencia explícito del fixture, no autenticidad,
detección de cambios que un proveedor oculte, instantánea distribuida
atómica ni vigencia futura. Cualquier aplicación posterior tendría que
revalidar el destino. No hay acceso real, red, escritura, autorización,
persistencia nueva, elección de proveedor, ni invocación a DP-006/007.
No se acreditan SysListView32 clásico, Text moderno ni la integral
nativa de cien lecturas de DP-003.

## Reproducción desde la raíz

```sh
export PYTHONPATH=prototipos/dp-004a:prototipos/dp-004b:prototipos/dp-005:prototipos/dp-008
PYTHONHASHSEED=1 python3 -B -m unittest discover -s prototipos/dp-008 -v
PYTHONHASHSEED=31337 python3 -B -m unittest discover -s prototipos/dp-008 -v
python3 -B -m unittest discover -s prototipos/dp-005 -v
```
