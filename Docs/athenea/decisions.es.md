# athenea para Unreal: decisiones

Copyright (c) 2026 jesus luque.

Cada cambio que este fork hace a StarLightGS (upstream 8720289), por qué se
hizo, lo que se midió y lo que no está hecho. Lo más reciente al final. Cómo
usar el plugin está en `operations.es.md`; cómo está organizado el código, en
`development.es.md`.

## Contenido

1. [El fork y dónde se ejecuta](#1-el-fork-y-dónde-se-ejecuta)
2. [Defectos de upstream corregidos antes del build](#2-defectos-de-upstream-corregidos-antes-del-build)
3. [Build contra UE 5.8.4](#3-build-contra-ue-584)
4. [El primer frame](#4-el-primer-frame)
5. [Armónicos a lo largo de la vista](#5-armónicos-a-lo-largo-de-la-vista)
6. [Un PLY de athenea indica sus ejes y su espacio de color](#6-un-ply-de-athenea-indica-sus-ejes-y-su-espacio-de-color)
7. [ParticleFields USD mediante el OpenUSD de UE](#7-particlefields-usd-mediante-el-openusd-de-ue)
8. [.athc empaquetado, decodificado en la GPU](#8-athc-empaquetado-decodificado-en-la-gpu)
9. [La curva sRGB, no una potencia de 2,2](#9-la-curva-srgb-no-una-potencia-de-22)
10. [Tiempos](#10-tiempos)
11. [Transferencia, el cuerpo y el pulido](#11-transferencia-el-cuerpo-y-el-pulido)
12. [.splat, .spz, .sog y glTF](#12-splat-spz-sog-y-gltf)
13. [Lo que no está hecho](#13-lo-que-no-está-hecho)
14. [Niveles de detalle](#14-niveles-de-detalle-9-nov)
15. [Medios de gaussianas](#15-medios-de-gaussianas-9-nov)
16. [Secuencias](#16-secuencias-9-nov)
17. [El resto de las gaussianas de athenea](#17-el-resto-de-las-gaussianas-de-athenea-11-nov)
18. [Los armónicos de una nube con esqueleto, y el antialiasing de origen de un .athc](#18-los-armónicos-de-una-nube-con-esqueleto-y-el-antialiasing-de-origen-de-un-athc-13-nov)
19. [La profundidad de los splats para lo que se dibuja después, y UE 5.9 leído](#19-la-profundidad-de-los-splats-para-lo-que-se-dibuja-después-y-ue-59-leído-11-dic)
20. [Compilado contra UE 5.9](#20-compilado-contra-ue-59-15-dic)

## 1. El fork y dónde se ejecuta

Se eligió StarLightGS (CoSTAR National Lab, MIT) como base porque ya hace en
UE lo que athenea necesita primero: un asset de gaussianas, un prepass de
compute con culling de frustum y HZB y proyección EWA, un único radix sort
global por vista, y un draw indirecto de quads instanciados mezclados sobre la
escena. Lo que le falta es lo que hace que las nubes de athenea sean de
athenea: color dependiente de la vista, los formatos de athenea, niveles de
detalle y transferencia. `DESIGN.es.md` da el orden.

Se compila y se prueba en un portátil Windows (RTX 3070 Laptop GPU, 8 GB) con
UE 5.8.4 del launcher de Epic.

## 2. Defectos de upstream corregidos antes del build

Encontrados leyendo el código, corregidos antes de cualquier build (commit
51a9446):

- **Un append más allá del buffer.** El prepass añade los splats visibles a
  un único buffer de `r.Gaussians.MaxSplats`. Upstream solo comprobaba que el
  inicio de un grupo estuviera dentro, así que el grupo que cruzaba el final
  escribía más allá. DX12 descarta esas escrituras; Metal y Vulkan no. Ahora
  el grupo conserva lo que cabe y el contador se fija a la capacidad.
- **Sin pre-exposure.** El color sin iluminar es luz de escena, y todo lo
  demás en SceneColor se multiplica por la pre-exposure de la vista; los
  splats no. Ahora sí, en el pixel shader, solo en la ruta sin iluminar.
- **El límite del vértice de sombra.** El vertex factory leía un splat más
  allá del recuento (`Index > Count` donde se quiere decir `>=`).

## 3. Build contra UE 5.8.4

Upstream dice que soporta 5.8; no compilaba con el 5.8.4 del launcher (commit
bb201b1):

- **Includes.** Las cabeceras de UE 5.8 ya no traen lo que upstream daba por
  supuesto: `ShaderParameterMacros.h` y `UniformBuffer.h` para los uniform
  buffers, `VertexFactory.h`, `SceneManagement.h`, `SceneView.h`,
  `MeshBatch.h`, `Materials/MaterialInterface.h` y `Materials/Material.h`,
  `Engine/World.h`, `UObject/ConstructorHelpers.h`, `Misc/Paths.h`,
  `PrimitiveUniformShaderParameters.h`, `RenderingThread.h`,
  `RHICommandList.h`, `RHIResourceUtils.h`. Unos 680 errores antes; ninguno
  después.
- **Categorías.** UHT en 5.8 exige una `Category` en cada propiedad y función
  expuesta al editor o a Blueprints; upstream tenía diez sin ella.

La máquina también necesitó dos cosas fuera del código: desactivar Windows Smart App Control (bloqueaba la propia DLL
de reglas de UnrealBuildTool) y añadir el SDK de .NET Framework 4.8 a las
Build Tools.

## 4. El primer frame

Cinco defectos más separaban un build correcto de una imagen:

- **El plugin se empaquetaba sin su contenido** (commit d9a9174):
  `"CanContainContent": "true"` es una cadena, que 5.8 lee como false, así que
  `BuildPlugin` descartaba `Content/` y el constructor del componente fallaba
  en un assert por un material ausente. Ahora es un booleano.
- **`&=` sobre un bool.** El código de culling combinaba la visibilidad con
  `bVisible &= ...`, que el compilador de shaders de 5.8 rechaza (X3020). Seis
  sitios escriben ahora `bVisible = bVisible && (...)` (commit 0a89bfb).
- **Demasiados UAVs para SM5.** El prepass enlaza 10 UAVs; SM5 permite 8. El
  plugin necesita un proyecto solo SM6 (operations §3).
- **Permutaciones de lightmap.** El vertex factory declaraba
  `SupportsStaticLighting` pero no lee coordenadas de lightmap, así que todas
  las permutaciones de base pass con lightmap del material predeterminado
  fallaban al compilar. El factory solo dibuja profundidad de sombra; el flag
  ya no está (commit 07c6c4a).
- **Bounds sin inicializar.** `FGaussianSplatData::Bounds` no tenía
  inicializador, lo que el test de inicialización de miembros de UE notifica
  al cargar; ahora empieza a cero (commit 4968e2b).

La primera imagen (peón, 325 833 gaussianas, sin iluminar): dibujado, derecho
tras una rotación del actor, y diminuto, porque la cámara estaba encuadrada
sobre los bounds del actor, que incluyen el billboard del editor (128 cm); los
bounds del componente (unos 4 × 4 × 7 cm) lo encuadran.

## 5. Armónicos a lo largo de la vista

Upstream reserva 45 floats por splat para los grados 1 a 3, nunca los importa
(el importador rellena el array con ceros) y nunca los lee: todas las nubes se
dibujaban solo con su base colour. Commit 7ed3cf4:

- El importador PLY lee `f_rest_0..44` cuando están los 45 y los conserva en
  el layout del fichero, splat a splat.
- El prepass los evalúa (`GSColor.ush`, las constantes y signos de 3DGS) a lo
  largo de la dirección del ojo al splat. Esa dirección se lleva al espacio
  local del asset, y luego al marco del fichero mediante `FileAxisX/Y/Z`,
  porque los armónicos se ajustaron en los ejes del fichero, no en los de UE.
- La ruta iluminada no los usa: su color es un albedo.

**Comprobado contra athenea.** El raster de athenea renderizó el mismo PLY
desde las mismas tres cámaras (frontal, lateral, alta), con la autoexposición,
el bloom, el motion blur y el anti-aliasing temporal de UE desactivados.
Forma, encuadre y los reflejos de la cabeza de vidrio caen en los mismos
sitios en las tres vistas, incluida la mancha oscura de la cabeza vista desde
arriba. La única diferencia es el color de la cabeza, que el tonemapper
filmic de UE lleva del verde azulado hacia el blanco; eso es la transformación
de display de UE, no los splats.

## 6. Un PLY de athenea indica sus ejes y su espacio de color

`athenea flatten` escribe `comment athenea flatten: degree 3, sRGB
display-referred, y up, metres`. El swizzle predeterminado de upstream (Z, X,
−Y) es la convención de COLMAP con y abajo, así que el peón de athenea, con y
arriba, entraba boca abajo, y su color se tomaba como lineal. El importador
lee ahora el comentario (commit 7ed3cf4, operations §4.2): `y up` da (X, Z,
Y), `metres` escala 100, `sRGB display-referred` linealización. La elección
por asset se hace a partir del fichero, no a mano.

**La gamma pasa a la GPU.** Upstream elevaba el base colour a 2,2 en la CPU,
antes que nada; con armónicos eso es incorrecto, porque un color
display-referred es la suma de todas las bandas y se linealiza una vez,
después de la suma. La CPU ya no limita ni aplica una gamma; el prepass limita
a cero y linealiza después de sumar.

## 7. ParticleFields USD mediante el OpenUSD de UE

La elección: leer la propia exportación `.usd` de athenea en lugar
de inventar un fichero de intercambio. El importador USD de UE no conoce ni
`ParticleField3DGaussianSplat` ni los `primvars:athenea:splat:*` de athenea,
así que el plugin lee el stage él mismo, mediante el OpenUSD que UE incluye en
su plugin USDCore (0.26.3, que tiene los esquemas ParticleField) (commit
7591c05).

- Lee lo que lee el propio lector de athenea (operations §4.3).
- Su factory reclama un fichero USD solo cuando el stage contiene un
  ParticleField de gaussianas, con una prioridad mayor que el importador de
  UE, así que cualquier otro stage sigue yendo al de UE.
- **Versiones de fichero.** athenea escribe con OpenUSD 26.08 y UE lee con
  26.03; los 40 ficheros `.usdc` recientes comprobados usan todos crate 0.8.0,
  que ambos leen.

**Medido.** La exportación USD del peón (`.usdc` de 76 MB) se importa en unos
2 s: 325 833 gaussianas, grado 3, sRGB.

**Licencia.** OpenUSD está bajo la Tomorrow Open Source Technology License 1.0
(la Apache 2.0 modificada de Pixar). UE lo distribuye bajo esa licencia; el
plugin enlaza contra la copia de UE y no redistribuye nada de él.

## 8. .athc empaquetado, decodificado en la GPU

Un `.athc` contiene el empaquetado de dispositivo de athenea: 32 bytes por
splat antes de los armónicos, y 23 palabras de armónicos f16 en grado 3,
frente a 236 bytes como floats. Convertirlo en la CPU rompería la regla de
athenea de que la CPU solo copia bytes, y cuadruplicaría lo que guarda el
asset. Así que (commit 2e98148):

- El importador copia los chunks del nivel más fino tal como están en el asset
  (`bPacked`: `PackedPositions`, `PackedShape`, `PackedSH`).
- Cuando se crea el recurso, `GSDecode.usf` escribe los buffers float que
  leen los pases, un thread por splat: la rotación de las tres menores, los
  logs de escala f16, el base colour f16 y los coeficientes rest, con el mismo
  mapeo de ejes, convención de escala y regla del cuaternión que usa el
  importador PLY.
- Los bounds salen de la cabecera del fichero.

**Medido.** El `.athc` del peón (60,6 MB, 5 chunks, 8 niveles) se importa sin
leer los niveles. Desde las tres cámaras, él y la exportación USD renderizan
igual: diferencia absoluta media de 3,8 × 10⁻⁶, RMS de 3 × 10⁻⁴ en una escala
de 0 a 1; los pocos píxeles que difieren más (como mucho 0,21) están en bordes
de splats, donde las rotaciones de 10 bits y los logs de escala f16 del
`.athc` difieren de los floats de USD.

**Versión 3, la de la web.** sparkwebGPU escribe `.athc` v3 para el navegador
(su `docs/docs/athc-v3.md`): los valores de la v2 en secciones y tiers, las
secciones de cada bloque con gzip y almacenadas como las palabras de la v2,
como planos de bytes o como planos de bytes de diferencias de 16 bits, de
modo que una nube publicada es una de estas. En lugar de deshacer los planos
en la CPU, el importador conserva el `CORE` y el `SHRS` de cada bloque tal
como quedan almacenados tras el gunzip, con una tabla de bloques, y un solo
kernel lee una palabra en cualquier codificación: en su sitio para las
palabras, cuatro bytes de cuatro planos para los planos de bytes, y desde un
scratch para las diferencias, que un pase suma antes, un thread por palabra de
las filas de un bloque (las dos lanes de una palabra tienen un solo dueño, de
modo que dos threads no escriben la misma palabra). La CPU descomprime y
copia, nada más.

- **Comprobado.** El fixture `every_stream` de sparkwebGPU existe como v2 y
  como v3 en cada codificación, los mismos 300 splats (sus bytes de `CORE` y
  `SHRS` decodificados son idénticos). Capturada desde la misma cámara, cada
  v3 difiere de la v2 en 0,0001 a 0,005 de media, y la v2 difiere de sí misma
  en 0,0007 de una ejecución a otra: unos pocos splats mayores que el
  encuadre, cerca de la cámara, se dibujan o no de una ejecución a otra (desde
  otro lado, uno de ellos cubría la mitad del encuadre en unas ejecuciones y
  nada en otras). La decodificación está dentro de ese ruido; el fixture no es
  una prueba más afilada que esta desde una cámara.
- **Páginas de banda de error.** Una pieza publicada (la parte superior del
  peón, `car_M_Pawn_Top_W`, 698 791 nodos en 233 páginas) es un árbol
  paginado: cada bloque, una página de hojas y fusiones juntas, sin chunks. Su
  sección `TREE` cuenta los hijos de cada nodo; el decodificador la lee y
  dibuja una fusión sin opacidad, de modo que solo se ven las hojas, hasta que
  se lean los niveles. Sus dos arrays de una palabra se cortan de la tira de
  filas enteras que deja el escritor (la página de un nodo y el sitio de su
  primer hijo con la cuenta, una junto a otra), así que la palabra w del nodo
  e es la palabra 2e + w de esa tira. Leída como dos columnas, la mitad de
  las fusiones no contaba hijos, y en el peón entero las gruesas -- de 1 a
  2 cm sobre una pieza de 4 cm, con opacidad 0,99 -- quedaban detrás como un
  cuadrilátero inclinado y una elipse blanca. Sus unidades son metros y la pieza es pequeña: la
  cabeza de un peón de ajedrez, de 2,2 cm de ancho, así que una cámara que la
  encuadraba quedaba dentro del plano cercano de 10 cm de UE y no dibujaba
  nada; el nivel escala el actor por 100 (esta nota llamó primero mal a las
  unidades). En el grado 0 una cabecera v3
  dice una palabra de armónicos, como la palabra ficticia de la v2; la primera
  comprobación la rechazó.
- **Una nube TX desde el fichero de la web.** Las secciones se describen una
  vez (sus palabras y arrays) y cada bloque nombra el lugar, la codificación y
  el scratch de cada sección, de modo que una lectura toma cualquier palabra de
  cualquier sección y un pase suma cualquier palabra codificada por
  diferencias. Una sección CPCA (Sloan et al. 2003, la codificación 3 de la
  web) la reconstruye un thread por elemento en el scratch, en el orden de
  operaciones del decodificador de la web: la media, luego cada coeficiente por
  su paso por su dirección, en f32, y después la mitad más cercana. Un último
  kernel escribe la transferencia, metallic, la superficie (normal, roughness,
  lobes, los bits de la palabra pbr), las celdas y el campo en los buffers que
  llenan los arrays del importador de USD, de modo que el shading no sabe de
  dónde vinieron.
- **Comprobado contra el USD.** La nube de prueba TX de athenea
  (`paint_tx.usdc`, 272 907 gaussianas, transferencia de 112 valores, celdas
  de 16 × 16, el material) escrita a `.athc` v3 con `usd-athc` de sparkwebGPU
  (las palabras de la v2, gzip), y después con su `athc-convert --planes`
  (cada sección en su codificación más pequeña: `CORE` y `TXIN` como planos de
  bytes, `MATL` como planos de diferencias, el resto palabras) y
  `--cpca 16,48` (la transferencia como CPCA: de 51,8 MB a 6,7 MB). Cada una
  dibujada bajo el mismo sky light desde la cámara de prueba, capturas lineales
  contra las del USD:

  | Fichero | Media | RMS |
  |---|---|---|
  | palabras, gzip | 0,00108 | 0,0045 |
  | codificaciones más pequeñas | 0,00109 | 0,0046 |
  | CPCA | 0,00142 | 0,0052 |

  Sobre valores de hasta 3. Las dos primeras son la transferencia f16 del
  fichero, el material en bytes y las normales de 16 bits contra los floats
  del USD; CPCA añade 0,0003, su propia pérdida. Una primera importación CPCA
  se rechazó: el tamaño en bruto de una sección CPCA en el índice de bloques es
  su tamaño decodificado, no el de su payload, y el gunzip se comprobaba contra
  él. El `.athc` guarda metros, de modo que su nivel no lleva ×100 (el stage
  USD dice centímetros con números de metros, y su actor sí); una primera
  captura con ×100 puso la cámara dentro del suelo.
- **El `.athc` v2 propio de athenea con una transferencia** sigue el mismo
  camino: un chunk v2 dispone los mismos arrays (posiciones, forma,
  armónicos, cola, el material, la transferencia, las celdas), de modo que el
  importador conserva los bytes de cada chunk y describe los arrays donde
  están, cada sección en palabras de la v2 y la transferencia entera como una
  sola sección. No se añadió ningún kernel. La nube de pintura escrita como v2
  (`athc-convert --v2`, 115,8 MB) contra el USD: media 0,00113 (RMS 0,0049);
  contra la v3 en palabras, 0,0006. Un fichero v2 de grado 0 escrito por las
  herramientas de la web guarda una palabra de armónicos, que la comprobación
  de la cabecera v2 rechazaba; ahora se acepta.

## 9. La curva sRGB, no una potencia de 2,2

athenea linealiza una nube display-referred con la curva sRGB
(`cloudLight` → `srgbToLinear`). El plugin había usado la potencia 2,2 de
upstream, que se aparta de ella en las sombras. Ahora usa la curva (commit
2e98148).

## 10. Tiempos

La vista frontal del peón (325 833 gaussianas, grado 3) a 1280 × 720, desde
el nivel del PLY, en modo `-game` con el CSV profiler, un límite de 30 fps,
en la RTX 3070 Laptop GPU del portátil Windows, comprobada libre (61 °C al empezar, 65 °C
al acabar). Medianas de los últimos 300 de 450 frames:

| Etapa | Mediana | Más rápido |
|---|---|---|
| Prepass (`GPU/GaussiansPrePass`): culling, proyección, armónicos | 2,40 ms | -- |
| Sort (`GPU/GaussiansSort`) | 1,29 ms | -- |
| Raster (`GPU/GaussiansRaster`) | 5,34 ms | -- |
| Los splats, las tres juntas | 9,0 ms | -- |
| El frame entero en la GPU (`GPUTime`) | 11,90 ms | 11,44 ms |

El raster de athenea dibuja el mismo frame en **14,1 ms** (el mejor de su
ejecución) en un Apple M5 Pro. Son máquinas distintas, así que esto dice que
el plugin está en el mismo rango que el raster de athenea, no cuál es más
rápido; una comparación en una misma máquina necesita athenea compilado en
la misma máquina Windows.

Dos ejecuciones anteriores no son válidas y se conservan como lo que no hay
que repetir: una dio 440 ms por frame mientras otro trabajo (en
WSL, que `nvidia-smi` no lista) tenía la GPU al 100 % y a 780 MHz; la otra,
sin límite de frames, calentó la GPU a 87 °C y la limitó a 780 MHz durante la
ejecución, y dio 84,6 ms para los splats. Los frames se miden ahora con un
límite de 30 fps en una GPU comprobada libre, y el fichero del profiler se
copia solo cuando deja de crecer.

## 11. Transferencia, el cuerpo y el pulido

Una nube TX no lleva radiancia: su color es un albedo, y un frame la ilumina a
partir de la transferencia que athenea horneó en cada gaussiana. La primera
etapa del port es el cuerpo: `albedo (1 − metallic) ⟨T_direct + T_indirect, L⟩`,
con `L` la radiancia del cielo sobre los mismos 16 armónicos, el
`transferredBody` de athenea.

**El cielo.** El sky light de UE, proyectado en cada frame por un pase de
compute sobre esos armónicos en el marco propio de la nube (development
§5.2.1). Comprobado leyendo de vuelta de la GPU los 16 coeficientes y
proyectando el mismo HDRI en Python con la convención de domo de athenea
(UsdLux): con `SourceCubemapAngle` 180 coinciden a menos del 2,8 %, UE un
2,8 % más brillante. Una búsqueda entre los 48 mapeos de ejes con signo y los
giros alrededor de la vertical no encontró ningún espejo: el ángulo es lo
único que hay que fijar.

**La prueba.** La escena de la bola de pintura de athenea convertida con
`mesh2splat --transfer` (272 946 gaussianas, 16 valores directos y 48
indirectos cada una), bajo el mismo HDRI de estudio en ambos, desde la cámara
de la escena. La bola es un metal (metallic 1): no tiene cuerpo, y se dibuja
negra hasta que se porte el pulido. El suelo (albedo 1, metallic 0):

| | raster de athenea | UE, el cuerpo |
|---|---|---|
| media del suelo, lineal | 1,046 | 0,92 |
| el 5 % más oscuro (la sombra de la bola) | 0,372 | 0,38 |

Los valores de UE son los de la captura (operations §7.1) divididos entre su
exposición, 1,72, medida a partir de la radiancia media del cielo proyectado.
La sombra coincide; la media del suelo es un 12 % más baja, que es lo que
athenea añade mediante el sol que separa de este cielo (su log: un sol de
14,8° de diámetro) y con el que ilumina a través de los bits de direcciones
abiertas, todavía sin portar.

**El pulido.** El resto de la suma de athenea para una superficie opaca vino
después, función por función (`GSPolish.ush`): las capas de coat y sheen con
el oscurecimiento del coat de OpenPBR, las BRDF de entorno (dieléctrica con su
Fresnel exacto, conductora mediante el índice artístico de MaterialX, el metal
de Schlick), las celdas de direcciones abiertas leídas a lo largo del lóbulo
especular, y el campo reflejado acoplado al cielo por la transferencia
indirecta. Para ello el cubemap del sky light se sube a 1024 texels por cara
(128 por defecto). Medido sobre el mismo frame, frente a athenea, con el disco
de la bola ajustado a partir de la imagen de UE:

| | athenea | UE | UE / athenea | error relativo absoluto medio |
|---|---|---|---|---|
| bola | 0,058 | 0,071 | 1,22 | 0,47 |
| bola, mitad superior (el cielo) | 0,081 | 0,102 | 1,26 | 0,60 |
| bola, mitad inferior (el suelo, mediante el campo) | 0,035 | 0,041 | 1,16 | 0,16 |
| suelo | 1,032 | 0,934 | 0,91 | 0,11 |

Antes del campo la mitad inferior de la bola era negra: sus direcciones
cerradas no reflejaban nada.

**El sol.** athenea saca el sol de un cielo de sus armónicos y lo devuelve
como una luz direccional, sombreada por las celdas a lo largo de él y rebotada
a través de la transferencia indirecta (`env_sun`, `transferViewless`). El
pase del cielo hace ahora lo mismo (development §5.2.1): sobre 16384
direcciones, un histograma de la luminancia logarítmica da la mediana, el sol
es lo que queda por encima de max(16 mediana, 0,02 pico) a menos de diez
grados del pico allí donde el pico es 32 veces la mediana, y se conserva solo
donde es tan compacto como un disco. Para este HDRI UE lo encuentra en
(−0,37, 0,58, 0,72), con 17,4° de diámetro e irradiancia 1,49; athenea en
(−0,51, 0,63, 0,59), 14,8°, 1,35 (su propio recorrido del lat-long). Las
reflexiones todavía leen los mips prefiltrados de UE, que conservan el sol.

**Un viñeteo, no la transferencia.** Las tablas de arriba se midieron a
través del post-proceso de UE, cuyo viñeteo (0,4 por defecto) oscurece el
frame hacia sus bordes: una vista de depuración de un único color plano se
leía 1,27 en el centro y 0,95 abajo. Con el viñeteo desactivado en la
captura, el color plano es el mismo en todas partes y el factor de exposición
de la captura es 2,02. Medido de nuevo, sol incluido:

| | athenea | UE | UE / athenea | error relativo absoluto medio |
|---|---|---|---|---|
| suelo | 1,032 | 1,048 | 1,016 | 0,024 |
| bola, mitad inferior (el campo) | 0,036 | 0,037 | 1,046 | 0,091 |
| bola, mitad superior (la reflexión del cielo) | 0,082 | 0,094 | 1,156 | 0,554 |
| bola | 0,059 | 0,066 | 1,123 | 0,413 |
| la sombra de la bola (el 5 % más oscuro de athenea) | 0,270 | 0,304 | 1,127 | 0,172 |

El cuerpo y el campo coinciden; lo que queda está en la reflexión del cielo
en la bola: el sol todavía en los mips prefiltrados de UE y sin sombra allí,
y la pendiente de una reflexión nítida a lo largo de un splat, que athenea
dibuja y esto no (sus ventanas se difuminan).

**El cielo sin su sol en las reflexiones.** athenea prefiltra su cielo con el
sol cortado (`env_residual`) y refleja el sol analíticamente a través de cada
lóbulo (`sunReflectPdf`): la suma dividida se queda una cuarta parte corta para
un sol compacto. El plugin hace lo mismo: un cubo cortado, el cubo del sky
light leído a 256 texels por cara con los texels del sol (el corte de env_sun:
a menos de diez grados del sol y tan brillantes como el umbral con el que se
encontró) puestos a nada, filtrado por caja hacia abajo por sus mips; luego el
residual, cada mip muestreado con GGX a partir del corte a la rugosidad en la
que las capturas de UE lo ponen (128 muestras, cada una leída en el nivel del
corte que corresponde a su ángulo sólido). Medido sobre el mismo frame frente a
athenea (`tx_regions.py`):

| | cubo prefiltrado de UE | residual muestreado de los mips de UE | residual a partir del corte |
|---|---|---|---|
| bola | 1,117 (0,317) | 1,121 (0,394) | 1,081 (0,239) |
| bola, mitad superior | 1,181 (0,569) | 1,169 (0,704) | 1,124 (0,437) |
| bola, mitad inferior | 0,994 (0,067) | 1,027 (0,086) | 0,996 (0,043) |
| suelo | 1,017 (0,026) | 1,023 (0,031) | 1,012 (0,022) |

UE / athenea, con el error relativo absoluto medio. La columna del medio fue la
primera versión: cortaba el sol de los propios mips de UE, que están
prefiltrados a partir de todo el cielo, así que su sol es un halo bajo
cualquier umbral; se quedaba en el mapa y el sol analítico venía encima. Los
mips de caja del corte no contienen sol alguno. Lo que queda en la mitad
superior de la bola es la nitidez: athenea dibuja un coat liso por píxel (su
pendiente de reflexión) y muestra la sala en él, cosa que un color por splat no
puede.

**Tiempo** (`ue_time.sh /Game/TestTx`, RTX 3070, 1280 × 720, medianas de 300
frames): construir el residual en cada frame costaba 1,3 ms de GPU
(`GPU/GaussiansSky` 1,69 ms frente a 0,40 ms de la proyección sola); es del
mundo, así que se construye una vez por cubo y color de un sky light y se
conserva, compartido por todas las nubes TX. Conservado, `GPU/GaussiansSky` es
0,397 ms frente a 0,389 ms con el residual apagado, y `GPUTime` 11,90 ms frente
a 11,69 ms.

**Los lóbulos nítidos, por píxel.** Lo que el residual dejó en la mitad
superior de la bola fue la nitidez: athenea lee por píxel un coat suave (por
debajo de 0,2) y un pulido de base nítido (por debajo de 0,5), a lo largo del
espejo al que gira cada píxel según la curvatura de la superficie, y el color
único de un splat no puede mostrar una ventana reflejada dentro de él.
Portado (el lóbulo nítido de `SplatSlope` de athenea, `splat_project`,
`splat_blend`): se lee el operador de forma de la nube
(`primvars:athenea:splat:curvature`, `CURV`), el prepass gira la normal un
píxel a la derecha y hacia abajo, saca del color la lectura del centro y
entrega dos palabras de payload al raster, que lee de nuevo el residual y el
sol en cada píxel. Medido en el mismo frame:

| | el residual | y los lóbulos nítidos |
|---|---|---|
| bola | 1,081 (0,239) | 1,030 (0,124) |
| bola, mitad superior | 1,124 (0,437) | 1,048 (0,213) |
| bola, mitad inferior | 0,996 (0,043) | 0,997 (0,035) |
| suelo | 1,012 (0,022) | 1,012 (0,022) |

UE / athenea (error relativo absoluto medio). La ventana y las dos luces que
refleja el coat caen ahora donde las dibuja athenea. La nube de pintura como
`.athc` v3 (las codificaciones más pequeñas, y CPCA) da lo mismo (bola 1,033,
mitad superior 1,051); su v2 no conserva curvatura y se queda en la del
residual (1,085). `GPUTime` 11,84 ms frente a 12,07 ms con el residual
apagado: dentro del ruido entre ejecuciones.

**Vidrio.** El vidrio de una nube TX salía opaco en UE: el plugin no leía la
transmisión. La lente del raster de athenea se porta tal cual (`lensExit`,
`lensExitThrough`, `lensFarReflection`, `transmittedRoughness`, la rama del
vidrio sólido y el cuerpo como `body2`), con la transmisión y el bit de pared
fina en la ranura libre de la superficie y el índice como un valor de la nube.
El cristal del dragón -- surfels sin malla, horneados por el nuevo
`splat-transfer` de athenea -- se dibuja en UE como el vidrio lila claro que
dibuja el raster de athenea desde la misma cámara. Una pared fina se dibuja
con la opacidad de su fichero y su pulido base escalado por el
`thinWallGain` de athenea; no había a mano una nube TX con paredes finas para
medirla contra el fotograma de athenea.

Dos errores primero: la primvar de curvatura tiene tres valores por gaussiana
y se leía con el lector de uno por gaussiana, que la descartaba (la vista de
depuración 6 muestra qué condición se cumple); y un bloque de versión 3
crecido por la sección `CURV` a 29 palabras se rellenaba hasta 34, no los 32
por los que avanza el shader, de modo que leía las secciones de cada bloque
posterior desde un lugar equivocado (la bola CPCA salió al 3 % de athenea).

**Medidas que primero fueron erróneas, conservadas como lo que no hay que
repetir.** La captura HDR de UE satura cerca de 1, así que leía el suelo un
26 % oscuro y cada coeficiente proyectado como 1 aproximadamente; y el stage
de prueba dice centímetros (su root layer no fija unidades) mientras que sus
números son metros, así que la nube entró primero con 2 cm de diámetro.

## 12. .splat, .spz, .sog y glTF

El usuario pidió todos los formatos. Estos cuatro son los más comunes después
de PLY; athenea lee los tres primeros (`io/SplatReaders.cpp`, `io/Sog.cpp`) y
escribe el cuarto; el plugin los lee como lee un `.athc`: se conservan los
bytes del fichero, y un kernel por formato los decodifica (`GSDecodeSplatCS`,
`GSDecodeSpzCS`, `GSDecodeSogCS`, `GSDecodeGltfCS`).

- **Compresión.** Las versiones 2 y 3 de `.spz` son gzip, que deshace el zlib
  de UE; la versión 4 es zstd y `.sog` es WebP, y UE no incluye ninguno de los
  dos. Con el OK del usuario, el código fuente de sus decodificadores se tomó
  de los repositorios propios de los proyectos (zstd v1.5.7, libwebp v1.5.0,
  ambos BSD) y se puso en un módulo propio, `AtheneaCodecs`, solo de editor.
- **Ejes.** athenea gira un SPZ, derecha-arriba-atrás según el formato,
  negando y y z hasta la derecha-abajo-delante de un PLY 3DGS, el sistema en
  que lee sus PLY. El plugin compone ese giro con su mapeo de PLY, `(z, x, −y)`,
  en `(−z, x, y)`, de modo que un SPZ queda de pie como un PLY. Una primera
  versión tomó el sistema de PLY de athenea como y arriba, `(x, −z, −y)`, lo
  que dejaba derecho un gato pintado -- como lo deja la vista por defecto de
  athenea, que lee el sistema de un PLY como y arriba (las nubes de COLMAP
  piden allí `--rotate-x 180`) -- y dibujaba boca abajo un SPZ de versión 4
  escrito por splat-transform, frente al `.glb` que la misma herramienta
  escribió de la misma nube. El gato tiene coordenadas y abajo sin que la
  extensión de sistema de coordenadas lo diga: el fichero es el que está mal,
  y ahora queda boca abajo, como en athenea con una vista y arriba. Un
  `.splat` conserva los ejes de COLMAP, como un PLY 3DGS.
- **Comprobado.** Un SPZ de versión 2 (el gato, 206 232 gaussianas, rotaciones
  first-three), uno de versión 3 (404 092, smallest-three) y un `.splat` (el
  enano, 524 288) se importan y se dibujan. Una versión 4 (el `biker.spz` de
  PlayCanvas, 152 746, grado 0) se rechazó al principio: el grado 0 tiene
  cinco streams, no seis; ahora se lee.
- **`.sog`** sigue `io/Sog.cpp` y `scene/sog_decode.slang` de athenea: el zip
  y las imágenes WebP se deshacen en la CPU (libwebp, de `AtheneaCodecs`), y
  el resto es un kernel. Comprobado con el fixture propio de athenea,
  `sh3.sog` (64 gaussianas, versión 2, una paleta de grado 3), frente al PLY
  del que se escribió, ambos por los mismos ejes y espacio de color:
  diferencia media 0,0017 (RMS 0,015) entre los dos frames, que es la
  cuantización de SOG -- los dos frames del mismo par en athenea difieren en
  0,0014. Una primera ejecución leía el ancho de la paleta y sus coeficientes
  de color en los slots del otro, y los armónicos dibujaban un color negativo
  recortado a negro.
- **glTF** (`KHR_gaussian_splatting`) se lee como lo lee glTF: accessors de
  cualquier tipo de componente, normalizados o no, con cualquier stride. En
  vez de un kernel por cada disposición, el importador escribe una tabla de
  descriptores de accessor después de los buffers y un solo kernel lee
  cualquiera de ellos, así que un fichero cuantizado
  (`KHR_mesh_quantization`, el `COLOR_0` normalizado de PlayCanvas) no cuesta
  nada más. Los bounds son el `min` y el `max` de `POSITION`, que glTF exige,
  así que no queda aritmética sobre los datos en la CPU.
- **Los ejes de glTF** no son los de un SPZ: también +Y arriba, pero +Z es el
  frente del asset, donde el +Z de un SPZ es su parte de atrás. Los dos
  ficheros que splat-transform escribió de una misma nube (`biker.glb`,
  `biker.spz`) quedaron al principio de espaldas uno al otro; ahora glTF se
  toma como `(z, −x, y)`, y los dos frames difieren en 0,00044 de media (RMS
  0,0020), que son los colores de 8 bits y el punto fijo del SPZ.
- **El importador de glTF propio de UE** también toma `.glb`. El factory
  responde por un fichero solo cuando su JSON nombra la extensión, así que un
  `.glb` de malla se queda con Interchange; al soltarlo en el Content
  Browser, cuál de los dos pregunta UE primero no se ha comprobado (los
  scripts nombran el factory).

**El `.athz` de la escena web.** Lo que publica la web es un zip de una
escena y sus nubes `.athc`, así que con `.athc` v3 leído, la escena es un
bucle sobre sus ficheros: cada nube por el mismo lector, el cielo por el
importador HDR propio de UE. Una importación de UE crea un solo asset, así que
la primera nube es el asset pedido y las demás se crean a su lado. El pawn
publicado (`athenea-pawn.athz`, 455 MB: dos piezas del cuerpo de 1,78 M nodos
cada una, la parte superior de 0,70 M, transferencias CPCA, páginas de banda
de error) se importa de una vez, y se reilumina bajo su cielo. Lo que muestra
más allá del pawn (un cuadrado grande inclinado y una elipse blanca detrás) no
se entiende todavía: probablemente son nodos fusionados de las piezas del
cuerpo que se dibujan cuando deberían estar ocultos.

**El `.athz` de athenea, decodificado en UE.** El decodificador es el de
athenea (`athz_decode.slangh`, `athz_tables.slang`), portado a HLSL tal cual:
un grupo de 256 hilos son ocho tandas de 32 carriles, la tabla rANS de cada
plano en memoria de grupo, los carriles renormalizando desde un solo flujo de
palabras mediante una máscara, las transformaciones de prefijo sumadas a lo
largo de una tanda, las transformaciones de padre leídas del nivel superior. Su
salida son los arrays de un chunk de `.athc` en el scratch, así que los splats
pasan luego por los decodificadores de la versión 3 con una codificación más
(4: las palabras ya están en el scratch), la transferencia incluida. La parte
superior del peón (`top.athz`, versión 3, 292 056 gaussianas, 7 niveles
fusionados, 129 páginas, transferencia de 112 valores) frente a su fuente USD
(`M_Pawn_Top_W.usdc`) bajo el mismo cielo: diferencia media de 0,0019 en un
frame cuyos brillos llegan a 7; el `.athz` lleva el campo reflejado que el USD
de aquí no lleva. Los niveles fusionados se decodifican solo como padres de los
splats.

## 13. Lo que no está hecho

- **Transferencia (TX), más allá del pulido opaco:** una pared fina medida
  contra el fotograma de athenea, el ensanchamiento de la capa clara en un
  pliegue, la curvatura de un fichero v2, el cono de una luz sobre su tamaño
  (§17), y una captura del cielo en tiempo real.
- **Streaming de `.athc`.** El streaming de chunks (los niveles se cortan
  cada frame, §14, pero todos los chunks están en el asset); las normales y
  los extras. En la versión 3 el codebook de oclusión, los niveles de una
  nube con esqueleto y el tier compacto (los niveles fusionados de tipo 0,
  la transferencia zonal y el skin se leen, §17).
- **Otros formatos.** `.athv` (vídeo HEVC), `.athl` (las capas de luz de la
  web); la extensión de sistema de coordenadas de un SPZ; la transformación de
  un nodo de glTF, más de una primitiva de gaussianas, los accessors sparse y
  `EXT_meshopt_compression`.
- **La transformación del ParticleField** (una rotación tendría que girar los
  armónicos).
- **Defectos de upstream restantes** de `DESIGN.es.md`: los buffers
  transitorios dimensionados a `MaxSplats`, los 64 workgroups y los 32 bits
  del sort. (El desplazamiento del ViewRect, la normalización del GBuffer
  iluminado y el crash del importador con metallic/roughness están
  corregidos, §17.)
- **Almacenamiento f16** para las rutas PLY y USD, y su conversión en la GPU.
- **Tests automáticos** del render: los de los importadores ya están
  (development §7); los fotogramas se siguen comparando a mano con athenea.

## El paquete que hace BuildPlugin (8 nov)

`RunUAT BuildPlugin` compila el plugin sin unity build, cada fichero solo,
donde la compilación de un proyecto los había juntado. `GSplatImporter.h`
nombraba `class UGSplatAsset&` dentro de `namespace GSplatImporter`, lo que
declara un `GSplatImporter::UGSplatAsset` nuevo y vacío; juntos, un fichero
que había visto la clase real iba antes, y solo `GSplatSceneImporter.cpp`
fallaba (C2664, C2027). La cabecera declara ahora `UGSplatAsset` en el ámbito
global, antes del namespace.

Después, la compilación se paraba en ficheros que usaban tipos que nunca
incluían y que traía la cabecera precompilada compartida del proyecto: los del
RHI (`RHIFwd.h`, `RHIResources.h`, `RHIFeatureLevel.h`), los del render graph
(`RenderGraphFwd.h`, `RenderGraphResources.h`), `FGlobalShader`
(`GlobalShader.h`, `ShaderParameterStruct.h`), `TAutoConsoleVariable`
(`HAL/IConsoleManager.h`), `FPaths` y los mapeos de directorios de shaders
(`Misc/Paths.h`, `ShaderCore.h`), `TQueue` (`Containers/Queue.h`),
`FPackageName` y `UPackage` (`Misc/PackageName.h`, `UObject/Package.h`), y
`FSceneView`, declarado donde solo se nombra una referencia. En
`GaussianSplatInterface.h` los tipos del RHI eran la causa de los errores de
`override` del proxy: sin declarar, se caían los tres métodos del contador de
índices de la interfaz. Cada fichero incluye ahora lo que usa, y el paquete
compila.

## 14. Niveles de detalle (9 nov)

**El corte.** Un `.athc` versión 1 o 2 guarda niveles fusionados: los grupos
de cada nivel siguen a los splats en el asset con dos palabras por gaussiana
(la celda del octree y el nivel de un grupo, el grupo más fino de un splat), y
la pasada de culling decide por gaussiana como lo hace el `lod_cut.slang` de
athenea: un grupo se dibuja si su celda abarca como mucho `LodPixels` píxeles
en su punto más cercano al ojo y la de su padre no, un splat si la celda de su
grupo más fino abarca más. El árbol paginado de un fichero versión 3 se corta
como lo corta el `lod_tree_cut.slang` de athenea: el padre de cada nodo se
nombra al importar a partir de las palabras `TREE` de las páginas, y un nodo
se dibuja si es una hoja o es lo bastante estrecho en pantalla y su padre no.
El corte es por primitivo y por vista: el buffer de índices que escribe es el
del proxy, pero cada vista hace su culling y dibuja antes que la siguiente,
así que dos scene captures de pawn.athc en los mismos frames, a una y a
dieciséis veces la distancia de encuadre (LodPixels 8), coinciden cada una con
la misma vista dibujada sola (RMS 3e-5 y 1,5e-8).

**El kernel.** Un grupo fusionado lleva una opacidad de 5: el kernel más duro
de Spark, que athenea dibuja como `1 − (1 − g)^A`. Dibujado como cinco veces
una gaussiana, su alfa pasaba de uno en la mezcla premultiplicada, lo que
aclaraba su borde y oscurecía los splats de detrás: un corte lejano salía como
un enrejado. El pixel shader dibuja ahora la caída de athenea y el quad se
ensancha 0,7 (D − 1) desviaciones; un surfel plano devuelve su dilatación por
área (el `surfelPaid` de athenea).

**Medido** (`r.Gaussians.Athenea.LogSplats`, los splats de una nube enviados
al rasterizador; RMS de imagen frente al corte apagado, 768 px): pawn.athc
(325.833 gaussianas, 8 niveles) a 1 px dibuja 121.241 a cuatro veces la
distancia de encuadre (RMS 0,006) y 8.725 a dieciséis (0,005), 37 veces menos;
la primera nube del cuerpo de la escena web del peón (árbol paginado, 891.383
hojas) 279.890 y 10.394 (0,013; 0,011), 86 veces menos.

**Un `.athz`.** Sus niveles fusionados solo se decodificaban como padres de
los splats. Ahora se dibujan: cada nivel es un bloque tras los splats, leído
de donde lo dejó el decodificado en el scratch, y la transferencia CPCA de un
nivel se expande con una cabecera propia, así que una fusión se reilumina
como un splat. Las palabras del corte no pueden venir aquí de la CPU (las
colas van codificadas con rANS), así que una pasada las escribe en el
dispositivo a partir de las colas decodificadas. pawntop.athz a 1 px: 17.243
de 292.056 splats a dieciséis veces la distancia, RMS 0,0028.

**Una escena web partida en ficheros.** El cuerpo de la escena web del peón
son dos `.athc` cuyas hojas se completan entre sí; cada uno es un asset, y una
importación desde un script guarda solo el primero salvo que se guarden
también los demás, lo que hacía que el cuerpo pareciera roto.

**El presupuesto de splats.** Los buffers del frame caben `MaxSplats` splats,
y el prepass añade nube tras nube: pasado el final, las nubes dibujadas al
final perdían sus splats. Un vuelo sobre el pueblo de 106 M de gaussianas
(cuatro partes) perdía una parte entera durante tres segundos al cruzar el
acantilado, y la recuperaba al bajar la vista. Cada vista guarda ahora cuatro
palabras en el dispositivo: el prepass suma lo que quería antes del corte del
final, y en el corte del frame siguiente un kernel de un hilo escala el umbral
por la raíz cuadrada del exceso sobre el 85 % de la capacidad (los splats de un
corte van como el inverso del cuadrado de su umbral), y lo relaja un 3 % por
frame por debajo del 60 %. La CPU solo nombra el buffer de la vista. Medido en
el mismo vuelo, `LodPixels` 2 y 12 M, en `-game` (`LogSplats`): ningún frame
llegó al tope (como mucho 10,8 M); el factor llegó a 2,82 sobre el acantilado
y se quedó en 1 en lo alto y sobre los tejados. El primer frame de una vista
que se desborda aún pierde splats; una nube sin niveles de detalle no se
puede hacer más gruesa y se sigue cortando.

**La tasa de frames del vuelo** (1920 × 1080, RTX 3070 Laptop, frames por
segundo de reloj contados sobre ráfagas completas, medianas de cada tramo):
80 en lo alto sobre el mar, 18,7 cruzando el acantilado con todo el pueblo en
vista (GPU unos 60 ms: raster 39, sort 5,7, prepass 5,5, culling 4,3), 31,9
sobre los tejados. Con los quads de los splats tenues ajustados a su opacidad
y el corte escalonado, el mismo vuelo: 77,7, 17,1 y 36,4. Con `MaxSplats` 6 M
el frame de GPU del acantilado baja de 61 a 36 ms, con el pueblo lejano
dibujado como fusiones gruesas y redondas. Sin ventana, `FrameTime` no es la
duración del frame (operaciones §7.2).

**De delante a atrás** (10 nov). De atrás a delante se mezcla cada gaussiana
de cada capa, y el pixel shader escribía la profundidad de cada splat, así
que ningún fragmento se descartaba antes de sombrearse.
`r.Gaussians.Athenea.FrontToBack` N dibuja los splats sin iluminar del más
cercano al más lejano en un buffer propio, cada uno bajo lo que ya hay, con el
quad a la profundidad de su splat; los splats ordenados van en N lotes, cada
uno el doble del anterior, y tras cada lote un pase sobre la pantalla cierra
los píxeles que han llegado a 0,996 de opacidad. La imagen es la de atrás a
delante: diferencia media 0,04/255 en los frames del vuelo, 0,01 % de píxeles
por encima de 2/255. El mismo vuelo, frame de GPU, de atrás a delante frente
a 8 lotes: 12,1 y 9,2 ms en lo alto sobre el mar, 45 y 30 cruzando el
acantilado, 37 y de 21 a 24 sobre los tejados (de 22 a 33 y de 26 a 41-46
frames por segundo). 12 y 16 lotes midieron como 8. Un segundo target para la
velocidad cuesta unos 5 ms del frame del acantilado sea cual sea su formato
(la profundidad más cercana en R32F, o la velocidad en RGBA16F), así que solo
se escribe con un anti-aliasing temporal, lo único que la lee. 8 lotes es el
valor por defecto; los tests de automatización del plugin pasan con él. No hecho: la
ruta iluminada ya dibuja de delante a atrás, sin los lotes.

**El corte por el frustum** (`LodFrustum`, 10 nov). El pase de culling
cortaba los niveles y nada más, así que el prepass recorría cada gaussiana
del corte, en pantalla o no. Ahora el corte deja fuera además las celdas que
no alcanzan los cuatro planos laterales de la vista, como el corte con
presupuesto de athenea. El vuelo con él, de delante a atrás: los mismos
9,2 ms en lo alto, 28 frente a 30-32 sobre el acantilado, 20 frente a 25
bajando, de 11,4 a 12,4 frente a 21-22 sobre los tejados (de 78 a 92 frames
por segundo). Los frames son los del corte entero a nivel de calle (ningún
píxel por encima de 2/255) y al 0,05 % sobre el acantilado; con la celda
ampliada en una arista en vez de arista y media se perdían splats cercanos
en el borde inferior del frame (del 0,35 al 0,5 %). Los pases de sombras del
vertex factory dibujan la misma lista de índices, así que por defecto solo
se corta así una nube que no proyecta sombra.

**Los grupos juzgados una vez** (`LodGroupState`, 10 nov). El pase de
culling costaba 4,3 ms en cualquier vista del pueblo: cada uno de los 106 M
de splats leía la celda de su grupo del nivel más fino y la juzgaba, la misma
respuesta para todos los splats de un grupo. Un pase sobre los grupos
(`GSLodStateCS`, como `lodCutFinest` de athenea guarda su estado) escribe una
palabra por grupo, y cada splat lee la de su grupo. El vuelo, con el corte
por frustum: 7,9 frente a 9,2 ms en lo alto, 26,8 frente a 28 sobre el
acantilado, 9,5 frente a 11,5 sobre los tejados (107 frames por segundo); los
mismos frames.

**El corte por sus grupos** (`LodGroupRuns`, 10 nov). Una parte del pueblo
son 26,6 M de splats en 483 mil grupos del nivel más fino, y los splats de un
`.athc` van en orden de Morton: los de un grupo son un tramo, y los tramos
van en el orden de los grupos. Dónde empieza cada uno se lee una vez de las
palabras del corte al crear el recurso (cualquier otra cosa que aparezca ahí
deja los tramos sin usar), y donde ningún volumen de clipping recorta la nube
el pase recorre solo los grupos (`GSplatCullingGroupsCS`): un grupo que se
dibuja reserva sitio para su tramo con una suma atómica y lo escribe. El pase
de culling: 4,3 ms por vista, 3 con los grupos juzgados una vez, menos de 1
así. El vuelo con el corte por frustum: 6,1 ms en lo alto (165 frames por
segundo), 24,5 sobre el acantilado, 8,5 sobre los tejados; los mismos frames
(ningún píxel por encima de 2/255). No hecho: un `.athz`, cuyas palabras se
escriben en el dispositivo, y un árbol paginado.

**Los splats aclarados** (`LodThin`, 10 nov). Con el ojo en movimiento, el
sitio donde los splats de una parte dejan paso a su nivel fusionado más fino
se veía como una línea sobre el suelo, y el turno de cada grupo como un pop:
el último paso del corte es el mayor, una gaussiana fusionada por unos 55
splats en esta captura, y un umbral escalonado solo reparte dónde ocurre.
Dibujar los splats hacia su grupo (`LodMorphSplats`) quitaba la línea y
suavizaba el suelo cercano (un 28 % de la energía de bordes de un frame a 2,
un 47 % a 4). Aclararlos no: mientras la celda de un grupo abarca menos de
`LodThin` umbrales se dibuja una fracción de sus splats, que se reduce a la
mitad con cada paso igual de log r hasta un treintaidosavo, elegida por un
hash del splat. Los que se dibujan llevan la masa del resto. Toda por anchura
extendía los splats largos de un prado lejano sobre el horizonte; por anchura
y una opacidad por encima de 1 quedaban como esquirlas (athenea, a un
treintaidosavo). Así que: un poco por anchura, el resto por opacidad hasta 1,
y en la última mitad de la banda los supervivientes se dibujan hacia la
gaussiana fusionada del grupo, que es lo que son en el cambio. Con una banda
de 4, la bajada del vuelo: energía de bordes de un frame 24,6 frente a 19,9,
21,3 frente a 17,6 sobre el acantilado, casas donde había fusiones por todo
el pueblo, un 3 % más brillante. Además dibuja menos splats donde el límite
era el presupuesto: la bajada del vuelo 9,5 frente a 27,6 ms, el acantilado
12,8 frente a 26,7, 5 en lo alto; sobre los tejados 13,7 frente a 8,9 (el
aclarado de un splat es una cosa más que pregunta el prepass). Un splat que
se apagaba de un frame al siguiente hacía parpadear la banda: se desvanece en
el último 30 % de la fracción antes de su turno. Y el factor del presupuesto,
que subía a saltos y bajaba un 3 % por frame, movía de golpe la fracción de
todos los grupos: ahora se mueve un 1 % por frame, hacia arriba por encima de
nueve décimas de la capacidad y hacia abajo por debajo de tres cuartos, y solo
se responde de una vez a un frame que pedía más de lo que cabe. Activo por
defecto (4), con `LodMorph` 2 para los niveles fusionados.

Lo que quedaba del parpadeo de la banda se midió con la vista quieta
(`hold_sequence.py`) y el umbral barrido (`LodSweep` 1, sin presupuesto,
`LodPixels` 3), de modo que un frame solo difiere del siguiente por lo que
cambia el corte; la mitad de la segunda diferencia en el tiempo por debajo
del cielo, píxeles por encima de 4/255. Aclarado, 0,78 %; sin aclarar,
0,10 %. No era que un grupo llegara al cambio sin ningún splat o con tres:
con la opacidad de la gaussiana fusionada repartida entre los supervivientes
medía lo mismo, 0,80 %, y un grupo que acababa con exactamente un splat (una
fracción hasta 0,3 / n) aclaraba la banda tan deprisa que las casas quedaban
como manchas, 1,21 %. Era la opacidad: por encima de 1 una gaussiana es el
kernel duro y se dibuja sin lo que una pequeña devuelve, y un splat aclarado
de camino a una gaussiana fusionada de opacidad mayor que 1 lo cruzaba al
moverse la fracción, cada cruce un salto. Un splat aclarado se queda ahora
como mucho en 1 (o en la suya, si ya era mayor): 0,13 %, y desaparecen los
borrones duros y oscuros que dejaba por la banda. Con ello el turno de un
splat ya no es un hash sino su lugar en el run de su grupo por la razón áurea
(`LodThinTurn`): un grupo conserva su fracción de splats con uno más o uno
menos, repartidos a lo largo del run, y su primer splat nunca se quita, así
que ningún grupo queda vacío antes del cambio. Donde los splats de una nube
no están en los runs de sus grupos se mantiene el hash. athenea da los mismos
turnos: sus `starts` son estos runs. El frame de GPU del vuelo con ello, antes
y después (3070, 1080p): 6,6 y 6,8 ms en lo alto, 10,0 y 11,0 en la bajada,
13,2 y 13,4 sobre el acantilado, 15,2 y 15,6 en su peor punto, 13,5 y 13,1 a
pie de calle: un splat al que se pregunta su turno lee dónde empieza el run
de su grupo.

**El parpadeo del plano general** (10 nov). Visto entero desde lejos y sin
anti-aliasing, el pueblo parpadea de frame a frame al moverse el ojo. La
mitad de la segunda diferencia en el tiempo, |f(t) − (f(t−1) + f(t+1))/2|, en
48 frames de los primeros segundos del vuelo, píxeles por encima de 4/255:
1,69 % con `LodPixels` 2; 2,24 % barriendo además el umbral (`LodSweep` 1),
así que tres cuartas partes no son los niveles cambiando sino aliasing de
gaussianas sub-píxel. Lo que lo calma, con la energía de bordes de un frame al
lado (22,9 tal cual): `LodPixels` 3, 1,21 % y 23,0; `LodPixels` 4, 0,92 % y
20,8; `Dilation` 0,6, 1,31 % y 20,8; `Dilation` 1,0, 1,03 % y 18,9; el TSR
del motor, 0,61 % y 18,2. `LodPixels` 3 es lo que no cuesta nada, y dibuja
menos splats: 9,3 frente a 17,6 ms bajando, 18,5 frente a 22,5 sobre los
tejados, el acantilado igual (los 8 M del presupuesto en ambos casos).

**El corte con morph** (`LodMorph`, 10 nov). El `--lod-morph` de athenea, la
misma aritmética en el prepass: una gaussiana a una fracción del camino hacia
su grupo padre cuando el padre se acerca a su umbral. En el pueblo no bajó el
parpadeo de arriba (de 2,26 a 2,42 % con barrido, a 1,15 y 1,5) y una banda
de 1,5 quitó un 15 % de la energía de bordes de un frame sobre el
acantilado. Con los splats aclarados es solo de los niveles fusionados (2 por
defecto). El padre de un grupo se busca por su celda
en el nivel de arriba, con el tramo de grupos de cada nivel leído una vez de
las palabras del corte al crear el recurso.

## 15. Medios de gaussianas (9 nov)

Un ParticleField marcado con `primvars:athenea:splat:volume`
(`athenea vdb2splat`) es un medio: por gaussiana una sigma y una temperatura,
su albedo en el término constante del color, y las constantes del medio leídas
de los primvars del stage (`densityScale`, `albedo`, `volume:emission`,
`volume:emissionScale`, `volume:temperatureScale`,
`volume:temperatureOffset`). Cada gaussiana se dibuja con el alfa
1 − exp(−τ g): τ = densityScale σ √(2π) / √(rᵀ Σ⁻¹ r), su profundidad óptica a
lo largo del rayo por su centro, a partir de la covarianza de la propia
proyección, y g la gaussiana en imagen; llega al pixel shader como una
opacidad negativa. Su color es el de athenea: el albedo por la luz que
dispersa y (1 − albedo) por el brillo, el brillo el cuerpo negro de athenea
(Planck contra el ajuste CIE 1931, a luminancia σ_SB T⁴ / π · 10⁻⁶), calculado
por gaussiana en el prepass.

**Su sombra sobre sí mismo.** athenea lee su cloud shadow map en el centro de
cada gaussiana. Aquí, cada frame, la extinción del medio va a una rejilla de
64³ sobre los límites del primitivo (punto fijo, atómicas, una gaussiana hasta
tres desviaciones muestreada con a lo sumo nueve pasos por eje), y desde cada
centro se avanza hacia la luz direccional de UE y hacia cinco direcciones del
cielo de arriba; la luz dispersada toma las cuatro octavas de athenea
(Wrenninge). Medido con `ue_time.sh` en la explosión en el aire de EmberGen
reproduciéndose a 24 fps (20.000 gaussianas, 1280 × 720, medianas de 300
frames): la sombra 0,94 ms, el raster 4,3 ms, el frame de GPU 11,2 ms con ella
y 11,9 ms sin ella (lo mismo dentro de la dispersión entre ejecuciones).

**Frente a athenea.** El frame 40 de la bola de fuego tiene la misma forma que
el raster de athenea; el brillo cambia con la iluminación (el cielo de estudio
de UE frente al domo tenue y la luz principal de athenea), y no hay fase
anisótropa ni sombra entre el medio y otras nubes.

## 15.1 Memoria de GPU por gaussiana (9 nov)

Todo formato se decodifica en el dispositivo en los buffers que lee el
rasterizador: posición, escala, rotación, color y opacidad (56 bytes por
gaussiana) y los 45 coeficientes de resto. Eran 45 floats (180 bytes) para
cada gaussiana, reservados incluso para una nube sin ninguno. Ahora son
halves, dos por palabra y 46 por gaussiana (un relleno, para que ninguna
palabra tenga coeficientes de dos gaussianas y un hilo escriba solo sus
palabras), 92 bytes, reservados solo donde la nube dibuja alguno; los floats
de un PLY o de un stage USD se empaquetan en el dispositivo (GSPackSHCS). Así
la bicicleta (6,1 millones de gaussianas, sin coeficientes de resto) pasa de
1,44 GB a 0,34 GB y el jardín (5,8 millones, grado 3) de 1,37 GB a 0,86 GB.
Las imágenes son las mismas: RMS 3e-4 (PLY del jardín), 1,3e-6 (bonsái),
1,2e-4 (el .athc del jardín) frente a los floats. Sigue por frame: los
buffers transitorios del prepass a r.Gaussians.MaxSplats (unos 68 bytes por
gaussiana visible).

## 16. Secuencias (9 nov)

Un medio de `vdb2splat` es un fichero por frame. Un componente guarda una
lista de assets y cambia el que dibuja según pasa el tiempo (también en los
viewports del editor); cada frame es su propio asset y su propio recurso de
GPU, así que el cambio solo vuelve a crear el proxy. Setenta y dos frames de
20.000 gaussianas son unos 90 MB de USD. Reproduciendo a 24 fps los 96 frames
de la explosión en el aire en `-game` con un tope de 30 fps, el tiempo de
frame en 300 frames es de 33,3 ms de mediana, 34,6 ms de p99 y 35,1 ms como
máximo: los cambios no dejan parones.
No está hecho el streaming de una secuencia desde disco en vez de tenerla
entera.

## 17. El resto de las gaussianas de athenea (11 nov)

**Una nube que lleva un esqueleto.** Donde el stage de athenea guarda las
transformaciones de las articulaciones en cada time code (`skinningXforms`,
escritas por `mesh2splat --skinned`), el asset las guarda también, tras la
transformación de bind (C = X G, tres filas por articulación y pose): las 61
poses del gorrión son unos cientos de kilobytes, y nada ata la nube a un
Skeleton de UE, al que un ParticleField no puede enlazarse. La pose de bind se
queda en el espacio del fichero y el pase escribe el del componente (la
correspondencia de GSSplatData.ush para una nube empaquetada), así que el
kernel es el de athenea línea por línea y su salida es lo que ya leen todos
los pases. Corre una vez por familia de vistas, antes de las sombras; una pose
ya dibujada no se vuelve a calcular. Entre dos muestras las filas se mezclan
linealmente: con las 30 muestras por segundo que escribe la conversión, una
articulación gira unos pocos grados entre ellas. La pose del asset la
comparten los componentes que lo dibujan.

**La transferencia zonal** se reconstruye para cada gaussiana a partir de la
rotación que tiene cuando se lee su color -- en pose, en una nube con
esqueleto -- en los nueve armónicos que leen los demás; no tiene mitad
indirecta (athenea no la escribe para una nube con esqueleto), así que una
nube zonal tampoco tiene campo ni celdas.

**Visibilidad por partes.** La lectura es la de athenea: una parte no se
sombrea a sí misma, y el campo de cada otra parte se lee donde estaría la
gaussiana si esa parte no se hubiera movido, la inversa de la pose de su
articulación, calculada en el procesador una vez por pose (doce inversas de
3 x 4). Sus dos factores se guardan por gaussiana junto a la nube en pose,
escritos por el pase de skinning hacia la primera luz direccional de la
escena, así que no cuestan nada mientras la pose y el sol no cambian.

**Lámparas.** Una capa se empaqueta al importar (RGB9E5 por 2^14, el
`lightLayerPack` de athenea) para que el asset sea una palabra por grupo y
gaussiana; los pesos de los grupos son dieciséis float4 por draw, fijados con
un comando de render, así que atenuar una lámpara no vuelve a crear nada.

**La edición y la emisión** son la aritmética de athenea en el prepass: los
filtros y la caja de la edición sobre el splat tal como está guardado, y su
gradación después de las lámparas.

**Las luces locales** sobre una nube TX usan la atenuación de UE en vez de las
luces de athenea, para que una gaussiana junto a una malla se ilumine como la
malla; una rect se toma desde su centro, y la sombra de una luz son las
celdas abiertas de la propia gaussiana en su dirección (una dirección,
bilineal), no el cono de athenea sobre el tamaño de la luz.

**Los shadow catchers** leen los armónicos del cielo en cada celda abierta, no
el mapa prefiltrado que athenea lee para cada una: el horizonte bajo un cuerpo
queda algo más suave. La sombra más tenue (opacidad por debajo de 1/255 en el
centro de la gaussiana) se recorta como cualquier splat, donde athenea dibuja
un catcher entero.

**Defectos de upstream.** El `Mean` de un splat está en píxeles del render
target, como `SV_Position`, así que una vista cuyo rect no empieza en la
esquina lo dibuja donde va; el GBuffer de la ruta relit se lee dividido por su
alpha acumulado (una media, no una suma); el importador PLY solo escribe
metallic/roughness donde se dimensionó el array para ellos.

**Pendientes y el ensanchamiento del horneado.** Donde una nube TX guarda su
curvatura, un lóbulo demasiado rugoso para la ruta nítida (el pulido por
encima de 0,5, la capa clara por encima de 0,2) cambia a lo largo del splat
según el cielo leído en los espejos un píxel a la derecha y un píxel abajo,
dos diferencias rgb que viajan en la carga de los lóbulos nítidos bajo una
marca y que suma el pixel shader (el `SplatSlope` de athenea). Un lóbulo
nítido lee el cielo con la rugosidad de antes de que el horneado la
ensanchara por el giro de la superficie a lo largo de la gaussiana
(`bakeSpread`, la mayor curvatura principal por el tamaño mayor;
`unwidened`), ya que su espejo ya gira por píxel.

**Cryptomatte** es el id de 32 bits por gaussiana de athenea: una vista de ID
(sus tres bytes bajos como color) y un mate por componente; no hay salida
Cryptomatte en EXR con varias capas (el pase de ID de Movie Render Queue es lo
que se renderiza).

Las **sombras translúcidas** son estocásticas: el vertex factory da al
material de sombra la opacidad por su valor de recorte dividida por un número
uniforme por píxel, así que un píxel pasa la máscara tantas veces como la
gaussiana es opaca ahí, sin cambiar el material. Tras una variable de
consola, porque entonces todas las gaussianas entran en los pases de
profundidad de sombra (los millones de una captura donde antes solo las pocas
opacas).

Los **surfels** se dibujan desde el rayo de cada píxel, como los dibuja el
`splat_blend` de athenea: el pase de proyección escribe los dos ejes anchos
del disco como direcciones de píxel homogéneas divididas por la profundidad
del centro (seis medios flotantes) y su p, así que el pixel shader solo
necesita el centro que ya tiene. En un fixture de seis discos girados 0, 50 y
75 grados, duros y no, el frame coincide con el de athenea: error medio
0,008, 33,6 dB (sRGB de 8 bits; el peor píxel, 0,145, en el borde del disco
de 75 grados). La muestra de un surfel por debajo de 1/255 se corta, como la
corta el blend de athenea: su quad, ensanchado para la perspectiva del disco,
llega más allá de donde acaba el de una gaussiana, y sin el corte se veían
sus colas. La captura de la comprobación escribe un target sRGB sin curva de
tono y a 0 EV; un target lineal de 8 bits hacía que todos los frames de UE
parecieran más oscuros que los de athenea con la misma luz (el centro del
disco 0,618 0,263 0,121 frente a 0,618 0,266 0,125). La p de un surfel duro se lee
de USD; la de un `.athc`, que va en el logaritmo de su eje plano, aún no se
decodifica.

Los **niveles fusionados de un fichero versión 3** se leen como los de uno
versión 2: tras los chunks, cortados a partir de dos palabras por gaussiana.
Esas palabras se escriben en el dispositivo a partir de las colas de CORE
(`GSAthc3LodCS`), porque CORE puede venir en planos de bytes o en deltas que
la CPU no deshace; la fila de cada bloque lleva su nivel en la palabra que
sigue a sus secciones. Lo comprueban `Athenea.Import.Athc3Levels` (un
fichero de 9 niveles: las cuentas y el sitio del nivel más fino) y un cuerpo
TX a `LodPixels` 0, 1 y 40, cuyas fusiones gruesas quedan donde están sus
piezas. Un fichero con esqueleto sigue quedándose solo con sus splats.

**Tests de frame.** `Athenea.Frame.Surfels` y `Athenea.Frame.SparrowSky`
dibujan un fixture y lo comparan en el dispositivo con el frame de athenea
(`GSCompare.usf`: un histograma de pasos de sRGB de 8 bits, con el alfa de la
referencia enmascarando lo que athenea dibujó sobre un fondo que UE no
tiene). Los surfels coinciden (media 3,5 pasos, p99 28). El gorrión TX bajo
el cielo studio -- la sky light girada 180 grados, que es la cúpula de
athenea puesta en pie -- coincide con media 10,4 pasos, p99 45; sobre el
pájaro las medias lineales de UE son 0,95, 0,95 y 0,94 de las de athenea, y
el albedo que decodifican los dos es el mismo al 2 %. Una primera referencia
dibujada con la cúpula visible detrás del pájaro salía una quinta parte más
clara: la cúpula se veía a través de la cobertura parcial de las plumas,
donde el fondo de UE es negro; se dibuja con la cúpula iluminando y sin
verse (`athenea:domeVisible` desactivado, mediante `--render-settings` y un
prim de cámara). La normal de una gaussiana zonal es ahora su tercer eje
posado, como la toma el transferFrame de athenea, y no la normal en reposo
del fichero. athenea dibuja 81.785 de los 124.819 splats del fichero; UE,
todos.

**La capa K de un `.athz`** (el `readAthzSkinned` de athenea): la cuarta
capa de sus páginas se decodifica con los splats -- cuatro pares (joint,
peso) en floats y tres palabras de gradiente por splat -- y `GSAthzSkinCS`
los pasa a los buffers del skin (joint | peso unorm16 << 16, los gradientes
tal cual); el bloque de frames -- la transformación de bind de la geometría,
el time code de cada frame y la matriz de cada joint en la disposición por
columnas del skinner, tres filas en halves -- se convierte en las filas que
hace el lector USD, C = X G. El fichero guarda time codes y no la cadencia:
se toman a 30 por segundo. Los splats son los primeros elementos y los
grupos fusionados no tienen influencias, así que el corte de una nube con
esqueleto dibuja solo sus splats (umbral 0, sin adelgazar ni morph), como
el de athenea: escribe ceros en las influencias de un grupo fusionado («nada
los mueve»), y su respuesta para una nube que se mueve es un nivel de
detalle discreto, la nube convertida otra vez a una celda más gruesa con su
propio rig (`mesh2splat --lod-levels`), que esto aún no lee.
Comprobado con el `.athz` del gorrión (1.504.096 splats, 609 joints, 61
poses): la pose del vuelo a 0, 0,5, 1 y 1,5 s es la del gorrión USD.

**Tiempos** (RTX 3070 Laptop, 1080p, `-game`, medianas de 300 frames,
`Tools/athenea/ue_time.sh` sobre los niveles de `timing_level.py` en un
proyecto de prueba; ejecuciones alternadas). Los surfels dibujados desde el
rayo no cuestan nada medible: el cuerpo v3 de 421.911 splats con sus
niveles, raster 0,460 / 0,460 ms activado frente a 0,470 / 0,474
desactivado, el prepass 0,486 / 0,458 frente a 0,471 / 0,478. El `.athz` del
gorrión reproduciéndose y quieto tarda 52 ms de GPU por frame en los dos
casos (prepass 18,5, sort 8,7, raster 10,0): su pase de skin queda bajo el
ruido, y el coste son sus 1.504.096 splats dibujados enteros -- una nube con
esqueleto no tiene niveles -- y su transferencia zonal reconstruida cada
frame. El vuelo del pueblo (TestProj, 1920 × 1080, frames 60 a 1400 de
1500, medianas, cada ejecución empezada por debajo de 72 C, alternadas): la
1.2 tardaba 12,71 ms de GPU por frame; la 1.3 tarda 14,00 (de 13,38 a 14,47
en cinco ejecuciones), 12,35 con `r.Gaussians.Athenea.Surfels 0`. La
diferencia son los niveles fusionados del pueblo dibujados como surfels: una
nube empaquetada con niveles cuenta como que tiene surfels, ya que athenea
escribe una fusión plana como uno, y el registro del disco le cuesta al
prepass 0,6 ms escribirlo y al raster 0,5 ms llevarlo (un interpolante
`uint4`). Los shaders de dibujo se compilan con ese interpolante solo donde
una nube dibujada tiene surfels (`GS_SURFELS`), así que una nube sin
ninguno no paga nada; surfels 0 cambia los bordes correctos de los discos
fusionados por ese tiempo. La permutación no cambia los frames (surfels
3,49 pasos, gorrión 10,44).

El tier compacto (`CMPC`, el tier 4 de un fichero versión 3) es la ruta para
teléfono del reproductor web -- 56 bytes por nodo, bases CPCA conjuntas y
diccionarios de sombra, para que un teléfono dibuje una página reiluminada
sin los tiers 1 a 3 -- y no se lee: en una GPU de escritorio el plugin tiene
los tiers a los que sustituye.

Ni `.athz` ni `.athc` guardan su eje vertical, y el gorrión de athenea se
escribió desde un stage con z arriba: la opción de importación `bFileZUp`
lleva un fichero así a (X, −Y, Z) en vez de al (X, Z, Y) de y arriba. Es
solo el swizzle del importador -- el skin, los marcos zonales y el cielo se
evalúan en el marco del fichero y se giran con sus ejes --, así que nada más
cambia.

Un `.athc` no lleva dureza: el escritor de athenea (`lod/Athc.cpp`) no
guarda ninguna, así que un surfel duro solo llega al plugin por USD
(`primvars:athenea:splat:hardness`, que se lee).

No hecho aquí: el streaming por chunks y `.athv`.

## 18. Los armónicos de una nube con esqueleto, y el antialiasing de origen de un .athc (13 nov)

- **Armónicos en la pose de reposo.** La pasada de color leía los armónicos de
  una nube con esqueleto a lo largo de LocalView, la dirección del ojo posada,
  cuando son los de la pose de reposo (el ctest #347 de athenea, arreglado allí
  en 0aba6ebb). El recurso enlaza la copia de las rotaciones de reposo de la
  pasada de skin como `RestOrientations` (`Orientations` misma para cualquier
  otra nube) y `GSRestDirection` devuelve la dirección con R_rest R_posed^T,
  con `QuatToMatrix` como lo usa la vertex factory. Lo comprueba
  `Athenea.Frame.SkinnedTurned` (development): posada frente a girada, media
  13,98 -> 0,001.
- **El antialiasing de origen de un .athc.** El .athc de athenea lleva lo que
  su origen decía del filtro de Mip-Splatting en el relleno de la página 0, en
  el offset 136 (0 sin decir, 1 ajustada sin el filtro, 2 con él). El
  importador lo lee para las versiones 1 y 2 en `bNoMipFilter`, que pasa como
  el bit 8 de `ColorFlags`, y el prepass deja la compensación apagada para esa
  nube diga lo que diga `r.Gaussians.Athenea.MipPaid`: un .spz ajustado sin el
  filtro entraba un 5 % oscuro. `Athenea.Import.SourceAntialiasing`.
- **Una captura dibuja los splats que lista.** El motor aplica la lista de
  solo-mostrar de una captura y los componentes ocultos en su pasada de
  visibilidad, por la que no pasa la de los splats: cada actor de splats se
  dibujaba en cada captura. `IsSplatShown` ahora pregunta también por las
  `HiddenPrimitives` y `ShowOnlyPrimitives` de la vista con el id de
  primitiva del proxy; la pasada raster ya salta el proxy que rechaza.
  `Athenea.Frame.ShowOnly`: media 0 -> 29,7.

## 19. La profundidad de los splats para lo que se dibuja después, y UE 5.9 leído (11 dic)

**Lo que había.** La ruta relit escribe una velocidad por splat (con el
movimiento del objeto), ponderada por alpha, y su profundidad en el GBuffer.
La ruta sin iluminar, de delante atrás (la de por defecto), guardaba la
profundidad del splat más cercano que cubre un píxel en más de un cincuentavo
y hacía con ella la velocidad de la escena -- solo el movimiento de la
cámara -- y solo con un antialiasing temporal; no escribía profundidad, así
que el depth of field y todo lo que viene tras los splats veía el fondo de
detrás. El ghosting y las estelas del 8 nov (operaciones, Movie Render Queue)
se midieron antes de la ruta de delante atrás y no se han vuelto a medir.

**Lo que se añade**, las dos cosas apagadas por defecto, de modo que un frame
es el que era:

- `r.Gaussians.Athenea.DepthWrite` 1: la profundidad del splat visible más
  cercano escrita en la profundidad de la escena antes del post-proceso
  (`GSFrontDepthPS`).
- `r.Gaussians.Athenea.FrontDepth` 1: esa profundidad elegida de forma
  estocástica -- un splat la da tantas veces como cubre el píxel, con un
  número por píxel y frame girado por la profundidad del propio splat --
  para que la promedie un filtro temporal, en lugar del cincuentavo fijo.
- La velocidad hecha con esa profundidad se escribe también con motion blur,
  no solo con un antialiasing temporal.

La idea de una profundidad estocástica, y de una esperada (que la ruta relit
ya es), para splats mezclados viene de leer el plugin `GaussianSplat` de Epic
en UE 5.9 (informe de research del 11 dic); aquí no hay nada de su código.

**Comprobado.** `Athenea.Frame.Depth` (desarrollo §7): el fixture de surfels
a través de una lente enfocada lejos solo se desenfoca con la escritura (media
4,4 pasos, p99 71 entre los dos frames). Los demás tests no cambian: 17 sin
GPU, surfels 3,49 pasos, gorrión 11,1, esqueleto 0,001, show-only 29,7 (RTX
3070).

**Medido** (RTX 3070 Laptop, Movie Render Queue, el jardín a 768 x 768, el
color en la región de la nube contra los mismos frames sin antialiasing
temporal y con 8 muestras espaciales):

| Órbita | TSR | TSR otra vez | + DepthWrite | + FrontDepth 1 |
|---|---|---|---|---|
| 3,75 grados por frame (96 frames) | 35,27 dB | | 35,25 | 35,26 |
| 15 grados por frame (24 frames) | 35,07 dB | 35,10 | 35,16 | 35,14 |

TSR no deja ghosting en la ruta de delante atrás, y ninguna de las dos
variables lo cambia: dos renders del mismo ajuste están a 52 dB uno de otro,
uno con la escritura a 51 dB de uno sin ella. El motion blur es otra cosa: a
15 grados por frame sin la escritura arrastra la profundidad del fondo quieto
por encima de la nube (13,8 dB de la referencia sin blur), con ella el blur
se queda en los splats (23,9 dB; la referencia no tiene blur, así que la
cifra solo dice hasta dónde llegaban las estelas). Por eso `setup_mrq.py`
pone DepthWrite en sus modos con motion blur, y el valor por defecto sigue en
0 hasta conocer su coste.

**El coste.** El vuelo de la ciudad con los valores por defecto y un tope de
30 fps: frame de GPU 13,28 ms de mediana, raster 3,87 ms, como la 1.3 (13,4
a 14,5); con el último build de la iteración, 13,05 y 3,78 (12 dic, acabando
a 1365 MHz). Con la escritura el portátil se estranguló antes de acabar el vuelo
(780 MHz, 86 a 87 C), así que se cronometró de nuevo con un tope de 12 fps y
500 frames, que lo mantiene por debajo de 80 C; ahí la GPU baja su reloj
hasta que un frame llena su tiempo, y lo que se repite de una pasada a otra
es el tiempo del raster sobre el de la prepass:

| | Raster / prepass | Pasadas |
|---|---|---|
| Valores por defecto (sin segundo target) | 0,95 | 0,95, 0,95, 0,95 |
| DepthWrite 1, profundidad más cercana en 32 bits | 1,48 | 1,49, 1,48 |
| DepthWrite 1, profundidad más cercana en 16 bits | 1,30 | 1,30, 1,30 |

El segundo target le costaba al raster un 56 %, unos 2 ms de los 3,9 del
vuelo; guardado en 16 bits (`PF_R16F`) cuesta un 36 %. El paso de un half
float es una milésima de la profundidad -- 10 cm a 100 m --, más fino de lo
que necesita lo que la lee (una velocidad, un círculo de confusión, un blur),
y `Athenea.Frame.Depth` da la misma cifra con él, igual que TSR en la
órbita rápida (35,06 dB). Ese mismo target es con el
que se hace la velocidad con TSR, así que un frame con TSR se abarata otro
tanto. El valor por defecto sigue en 0: un tercio del raster es demasiado
donde nada lee la profundidad. Sin hacer: que la escritura se encienda sola
cuando hay motion blur; el movimiento propio de un splat (un actor que se
mueve, una nube con esqueleto, una secuencia) en la velocidad de la ruta sin
iluminar; una profundidad esperada ahí.

**UE 5.9, leído y no compilado** (rama `5.9` de Epic en 6f69c116 frente a
`5.8`; no se compiló nada, aún no hay 5.9 instalada). Los hooks de la view
extension que el plugin sobrescribe conservan sus firmas (5.9 añade uno antes
de la translucidez); `FViewInfo::GetSceneTextures`, `SubstrateViewData`,
`FScene::SkyLight` y las luces direccionales están donde estaban; los
parámetros del base pass de Substrate y los del HZB, que el plugin replica a
mano, no cambiaron; los shaders del motor que incluye solo cambiaron en el
comentario de cabecera. `FViewMatrices::GetProjectionMatrix` y
`GetViewMatrix`, obsoletos en 5.8, se sustituyen aquí por `GetViewToClip` y
`GetWorldToView`. Los flags del stream de id de primitiva del vertex factory,
que 5.9 renombra, no se usan. El importador de Epic reclama `.ply` y `.spz`
con la prioridad por defecto más uno; el factory de este plugin está en más
diez. Lo que queda solo se encuentra compilando: los cambios del render graph
y del compilador de shaders, UHT y el OpenUSD de USDCore.

## 20. Compilado contra UE 5.9 (15 dic)

UE 5.9.0 (del launcher, changelist 61469031) está junto a 5.8.4 en la máquina
Windows. El mismo código compila en los dos; rama `ue59`.

**Lo que pidió la compilación.** Dos cosas, y ninguna estaba en la lectura del
11 de diciembre (§19), que decía que los flags del id de primitiva del vertex
factory no se usaban: se usaban.

- **La cabecera del componente.** El plugin `GaussianSplat` de UE 5.9 tiene
  su propio `GaussianSplatComponent.h`, y UHT rechaza dos cabeceras con el
  mismo nombre aunque ese plugin esté apagado. La nuestra es ahora
  `GSplatComponent.h` (y su `.cpp`). Las clases conservan su nombre.
- **El vertex factory.** `EVertexFactoryFlags::SupportsPrimitiveIdStream` es
  `SupportsGPUScene` en 5.9, al tipo se le pregunta
  `SupportsGPUScene(FeatureLevel)` en vez de `SupportsPrimitiveIdStream()`,
  `AddPrimitiveIdStreamElement` perdió su índice de atributo para móvil, y
  `UseGPUScene` queda obsoleto sin nada en su lugar. Tres macros tras
  `UE_VERSION_OLDER_THAN(5, 9, 0)` eligen; nada más en el plugin sabe la
  versión.

Nada más: el render graph, el compilador de shaders, las demás reglas de UHT
y USDCore compilaron y funcionaron como estaban.

**Comprobado en 5.9.** Un `RunUAT BuildPlugin` limpio sin ningún aviso del
plugin; los 17 tests `Athenea.*` sin GPU; los cinco tests `Athenea.Frame.*`
en la RTX 3070 con las cifras de 5.8 (ShowOnly 29.701, SkinnedTurned 31.842 y
0.001 con pose, SparrowSky 11.110, Surfels 3.490; Depth 4.445 donde 5.8 dio
4.379). Los assets eran los guardados por 5.8. El mismo código sigue
compilando en 5.8 sin avisos.

**Junto al plugin de Epic.** Con `GaussianSplat` activado en el mismo
proyecto, la compilación, los 17 tests y los cinco de frame dan los mismos
resultados. Los dos plugins declaran `UGaussianSplatComponent` y
`AGaussianSplatActor`; viven en módulos distintos (`/Script/Gaussians` y
`/Script/GaussianSplat`) y el motor lo acepta, pero Python no los distingue:
avisa de que `unreal.GaussianSplatActor` y `unreal.GaussianSplatComponent`
son dos clases con un nombre, y los scripts de `Tools/athenea` usan esos
nombres. Sin decidir: un `ScriptName` propio para las dos clases (cambiaría
el nombre también en 5.8 y todos los scripts con él), o renombrar las clases
con una redirección. Sin probar: importar un `.ply` con los dos factories
activos, un nivel con actores de los dos plugins, y los dos puntos de
extensión de Epic.

**El vuelo del pueblo, sin cerrar.** A 12 fps sobre 500 frames (el método de
§19) el frame de GPU es 27.30 ms en 5.9 donde 5.8 dio de 26.75 a 27.16, con
el tiempo repartido de otro modo: culling 3.52 ms desde 5.4, el prepass 10.11
desde 9.2–9.3, el raster 10.29 desde 8.7–8.9 (raster sobre prepass 1.02
desde 0.95). Es una sola pasada, la que además compiló los shaders. La pasada
a 30 fps acabó a 780 MHz y 87 °C con 30.3 ms, lo que no dice nada: la máquina
estaba a 75 °C en reposo esa tarde. Hay que volar los dos motores uno tras
otro con la máquina fría antes de decir que 5.9 va tan rápido como 5.8.
