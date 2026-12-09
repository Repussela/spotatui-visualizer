# Spotatui Visualizer

Visualizador local para una pantalla horizontal (pensado para 11″). Spotatui
sigue siendo el reproductor: un plugin Lua envía a esta página la canción, la
posición, la portada y las letras que Spotatui ya conoce. No modifica ni
sustituye Spotatui.

La música puede sonar en otro equipo o en el móvil: el visualizer **no captura
ni reproduce audio**. Anima a partir de lo que Spotatui reporta y de los colores
de la portada.

## Requisitos

- Spotatui Desktop 0.48 o posterior con scripting habilitado.
- Python 3.10 o posterior.
- `ffmpeg` en el `PATH` para estimar BPM (opcional; sin él todo lo demás
  funciona).
- Conexión a internet solo para descargar la portada, las letras y el preview de
  30 s que se analiza; sin ella se usa una paleta de respaldo y lo que ya tenga
  Spotatui.

## Iniciar

1. Arranca el visualizador:

   ```sh
   ./run.sh
   ```

   Si el navegador no se abre automáticamente, visita
   `http://127.0.0.1:47621`. La ventana se abre a 1280×800; ajusta el tamaño con
   `VIZ_WINDOW=1920,1080 ./run.sh` si tu pantalla lo pide.
2. Copia el plugin a la carpeta de Spotatui:

   ```sh
   mkdir -p ~/.config/spotatui/plugins
   cp plugin/visualizer-bridge.lua ~/.config/spotatui/plugins/
   ```
3. Reinicia Spotatui para que cargue el plugin. Déjalo abierto y mueve la
   ventana del visualizador a la pantalla; `F11` o el botón ⛶ activa pantalla
   completa.

El puente solo escucha en `127.0.0.1`; la información y las letras no salen del
equipo. Para detenerlo, cierra el proceso de `run.sh` con `Ctrl+C`.

## Seguridad y configuración

- Al arrancar, el servidor genera un **token local** en
  `~/.cache/spotatui-visualizer/token` (permisos 0600). La página lo recibe
  inyectado y el plugin lo lee del mismo archivo; sin él, `/api/*` responde 401.
- `/api/health` y `/api/version` son públicos para diagnóstico.
- La configuración vive en `~/.config/spotatui-visualizer/config.json` y se
  edita con `GET/PUT /api/config`. El desfase de letra se guarda **por canción**.
- Las descargas salientes (portada, preview) **no siguen redirecciones** y
  comprueban la IP conectada, para que un host público no pueda rebotar hacia
  `localhost` o la LAN.
- `GET /api/version` indica la versión del visualizer y del protocolo.

## Modos

El modo **Portada + letra** es el predeterminado y se recuerda la última elección.

| Modo | Qué muestra |
|---|---|
| Portada + letra | Carátula grande, letra sincronizada y halo del color de la portada |
| Karaoke | Línea actual enorme que late con cada verso |
| Visualizador | Pulso, barras y color de la portada como protagonistas |
| Cinemático | Portada dominante, fondo en movimiento y zoom lento |
| Minimalista | Disco girando sobre un fondo psicodélico en flujo |
| Estadísticas | Tu historial: tiempo, tops, rachas, horas y recap |
| Descubrir | Redescubre, joyas ocultas, artistas nuevos y afinidades |
| Reproductor | Disco actual, cola, controles y dispositivo de salida |
| Traducción | Letra original y traducida, línea a línea |
| Mapa | Artistas, discos, pistas y listas conectados |
| Flow | Letra enorme, traducción pequeña y vídeo de YouTube de fondo |

Cambia de modo con el selector de la cabecera, con las teclas `1`–`9`, `0` o `Y`, o desde
**Ajustes** (⚙ o `S`). Allí también puedes fijar cuántas líneas de letra se
muestran, el desfase de la letra, la intensidad de los efectos, desactivarlos y
ocultar la letra (`L` alterna). `[` y `]` corrigen el desfase sin abrir Ajustes;
`P` abre el reproductor y, dentro de él, `Espacio` reproduce o pausa.

Para abrir directamente un modo sin cambiar el guardado:
`VIZ_MODE=karaoke ./run.sh`.

## Cómo funciona

1. Un plugin Lua dentro de Spotatui lee el estado de reproducción y las letras y
   hace `POST /api/state` al servidor local. No modifica Spotatui ni reproduce
   audio.
2. `server.py` sirve `web/` y expone la API local protegida por token: estado,
   configuración, portadas, estadísticas, letras de respaldo y traducción.
3. La página web pinta el modo activo, extrae la paleta de la portada y anima
   con el progreso, la letra y un BPM estimado.
4. Las estadísticas se construyen desde `~/.local/state/spotatui/history/listens.jsonl`
   en un índice SQLite local. Los contextos de playlist y las portadas llegan del
   plugin; las fuentes externas solo se consultan cuando faltan datos.
5. Todo se queda en `127.0.0.1`: el token y las cachés viven en
   `~/.cache/spotatui-visualizer/`.

## Estructura

```
server.py            servidor HTTP local y API
plugin/              puente Lua para Spotatui
web/                 interfaz (HTML, CSS, JS)
analysis.py          BPM/energía desde un preview de iTunes
stats.py             índice SQLite del historial
insights.py          contextos, artistas y recomendaciones locales
recap.py             recap anual y logros
export.py            exportación HTML/JSON
lyrics.py            respaldo de letras (LRCLIB, NetEase, Genius, Lyrics.ovh)
translate.py         traducción bajo demanda
related.py           artistas relacionados (Deezer)
art.py               carátulas (iTunes/Deezer)
netguard.py          HTTP saliente con comprobación de IP pública
spotatui_info.py     motor/calidad configurados en Spotatui
tests/               pruebas unittest
docs/                arquitectura, protocolo, privacidad y empaquetado
```

## Limitaciones

- Spotatui debe estar abierto y con scripting habilitado; el visualizador no es
  un reproductor.
- No hay captura de audio: los efectos son una interpretación del estado y de la
  paleta, no un analizador de la señal.
- El BPM es una estimación sobre un preview de 30 s; puede confundir mitades o
  dobles del tempo.
- Las letras externas dependen de servicios públicos y pueden cambiar o limitar
  peticiones; el interruptor de fuentes externas permite desactivarlas.
- Los nombres de playlist dependen de que el plugin pueda leerlos.

## Tipografía

En **Ajustes → Tipografía** puedes elegir el tipo de letra (Inter/sans, sistema,
humanista, redondeada, serif o monoespaciada) y una escala de 80–140 %. El
tamaño base se adapta automáticamente al ancho de la pantalla y la escala
multiplica todos los textos; la elección se guarda en el servidor y en el
navegador.

## Documentación

- `ROADMAP.md` — fases y criterios de aceptación.
- `docs/ARCHITECTURE.md` — componentes, flujo de datos y cómo añadir un modo.
- `docs/PROTOCOL.md` — contrato plugin ↔ servidor y endpoints.
- `docs/PRIVACY.md` — qué se guarda y qué sale a internet.
- `docs/PACKAGING.md` — instalación, servicio de usuario y kiosco.

## Estadísticas

El modo **Estadísticas** lee el historial local de Spotatui (`listens.jsonl`) y
lo indexa en SQLite (`~/.cache/spotatui-visualizer/stats.sqlite`). Muestra tiempo
escuchado, escuchas, artistas, rachas, top artistas y pistas, distribución por
hora y tasa de salto, con periodos de 7 días, 30 días, mes, año o todo.

- La lectura es local: no se sube nada.
- La ingesta es incremental y tolera líneas incompletas o corruptas.
- Los episodios cuentan para el tiempo total pero no para los tops de música.
- Si el archivo no existe, la pantalla muestra un aviso en lugar de fallar.
- **Calendario · último año** muestra un mapa de calor por día; se llena con el
  historial de Spotatui y con las importaciones.
- **Importar historial** acepta el ZIP de datos ampliados de Spotify o los JSON
  `StreamingHistory_*.json`, muestra una vista previa y omite duplicados. Todo
  se procesa en este equipo.
- **Ver recap** abre un resumen tipo Wrapped con totales, día y hora favoritos,
  rachas, artistas nuevos, top 5, “en este día” de años anteriores y logros.
- **HTML / JSON** descargan ese recap como archivo autónomo (sin scripts) o datos
  crudos.

## Importar el historial de Spotify

En **Estadísticas → Importar historial** puedes añadir tu historial oficial de
Spotify al índice local:

- ZIP de **datos ampliados** (`Streaming_History_Audio_*.json`), con pistas,
  podcasts y audiolibros.
- Los JSON clásicos `StreamingHistory_music_*.json` y
  `StreamingHistory_podcast_*.json`.
- Se pueden seleccionar varios archivos o arrastrarlos.
- Antes de importar se muestra cuántas escuchas hay, cuántas son nuevas, cuántas
  están duplicadas, el reparto entre música y podcasts y el rango de fechas.
- La importación usa la misma clave de deduplicación que Spotatui. Volver a
  importar el mismo archivo no duplica filas.
- Los datos no salen del equipo: los archivos se suben solo a `127.0.0.1` y se
  guardan en una carpeta temporal hasta que confirmas o cancelas.

Spotify entrega los archivos en su página de privacidad; el visualizador no
inicia sesión ni descarga nada por ti.

## Minimalista

El modo Minimalista convierte la portada en un **disco de vinilo** que gira
mientras suena la música (se detiene al pausar y acelera ligeramente con el
BPM). Detrás, un campo de flujo dibujado en canvas mueve fibras de color sobre
un fondo psicodélico que toma la paleta de la portada. Título, artistas, disco y
progreso quedan debajo, sin más paneles.

## Letra bilingüe

El modo **Traducción** muestra la letra original y su traducción en dos columnas
alineadas. Al entrar traduce automáticamente al idioma elegido en Ajustes (o en
el selector de la propia pantalla), conserva los tiempos de cada línea y resalta
la línea actual en ambos idiomas. Si no hay letra, lo indica; si la traducción
falla, deja el original y ofrece reintentar.

Es una pantalla pensada para leer y comparar: las líneas se desplazan juntas,
las de solo texto se pueden recorrer y las sincronizadas siguen el progreso.

## Mapa musical

El modo **Mapa** dibuja tu historial como un grafo interactivo:

- Nodos de **artistas, álbumes, pistas y listas/contextos**, con tamaño según
  reproducciones y colores por tipo.
- Aristas reales del índice: artista–pista, artista–álbum, afinidades y
  contextos compartidos.
- Arrastra los nodos, desplaza el fondo, acerca con la rueda y pulsa un nodo para
  ver imagen, reproducciones, tiempo, artistas y relaciones.
- Los nodos relacionados se pueden abrir desde el panel lateral.
- Cambia el periodo (7 días, 30, mes, año o todo) sin salir del mapa.
- **Recomendaciones dentro del mapa**: los nodos con anillo discontinuo son
  pistas redescubiertas, joyas ocultas o artistas nuevos de tu historial. Si
  hay red, el mapa añade además **artistas relacionados** de Deezer y los une con
  el artista del que salen. El panel lateral explica el motivo de cada sugerencia.

Se calcula en local con `/api/graph`; no consulta Spotify ni la biblioteca
completa. Solo los artistas relacionados usan Deezer, y el mapa local aparece
primero aunque esa consulta falle.

## Flow

El modo **Flow** está pensado para probar la letra grande con traducción:

- La letra original ocupa el centro con un tamaño grande; debajo, la traducción
  al idioma elegido aparece más pequeña y sincronizada, línea a línea.
- El botón **Vídeo** busca un vídeo de YouTube con la canción y la letra y lo
  pone de fondo, **silenciado**, sin controles y sin capturar audio. Si el vídeo
  no permite incrustarse, se prueban otros resultados y, si ninguno sirve, queda
  la carátula desenfocada como fondo.
- Puedes cambiar el idioma de la traducción desde la cabecera de Flow.
- La traducción se pide al entrar en el modo o al cambiar de canción; no hay
  traducción automática en los demás modos.

## Reproductor

El modo **Reproductor** controla la reproducción activa y permite elegir dónde
suena:

- Desplegable **Reproducir en** en la parte izquierda con los dispositivos de
  Spotify Connect que ve Spotatui. Al elegir otro, se transfiere la reproducción
  con `transfer_playback` y el botón de actualizar vuelve a pedir la lista.
- Muestra la canción, artistas, **disco actual**, carátula y el dispositivo donde
  está sonando, además del motor de Spotatui (`LIBRESPOT` o `SOLOIST · LOSSLESS`).
- Botones de **anterior, reproducir/pausar y siguiente**, barra de posición,
  volumen, **aleatorio** y **repetir** (desactivado, cola o pista).
- **Letra** debajo de los datos del disco y del volumen, con la línea actual
  resaltada cuando hay tiempos; si el proveedor no marca la letra como
  sincronizada, se usa la secuencia de tiempos para aproximar el resaltado.
- Pestaña **Disco actual** con las pistas del álbum (de la biblioteca de Spotatui
  o reconstruidas desde la cola) y pestaña **Cola** con lo que viene.
- Pulsar una pista la reproduce en el dispositivo activo con `play_uri`; para
  mover la reproducción a otro equipo se usa el desplegable superior.
- La web envía órdenes al servidor local y el plugin las recoge en su siguiente
  actualización de estado. Si Spotatui está cerrado, las órdenes caducan a los
  20 segundos.

El control requiere la versión del plugin incluida en este repositorio: reinicia
Spotatui una vez después de instalar o actualizar. Si el desplegable aparece sin
dispositivos, pulsa ↻ para pedir la lista otra vez.

## Descubrir y recomendaciones

El modo **Descubrir** usa el índice local del historial, sin cuentas ni servicios
externos:

- **Redescubre**: pistas que te gustaron y llevas días sin escuchar; cada fila
  indica la última vez que sonó.
- **Joyas ocultas**: canciones de artistas que oyes, con una sola reproducción.
- **Artistas nuevos**: primeros artistas escuchados en el periodo.
- **Artistas parecidos**: relacionados con tus artistas más escuchados.
  Se consultan en Deezer porque el plugin de Spotatui aún no expone los de
  Spotify; se cachean un mes y nunca se envía tu historial.
- **Suelen sonar juntos**: parejas de artistas que aparecen en los mismos
  álbumes o playlists.
- **Contextos** y **fuentes**: qué listas suenan más, con su nombre real, y desde qué dispositivo.
- **Artistas y su álbum**: artista, álbum más escuchado y reproducciones.
- **Carátulas**: las portadas de playlists llegan del plugin; pistas, álbumes y
  artistas se buscan en Deezer/iTunes y se cachean. Si no hay imagen, se muestra
  una nota musical en lugar de un hueco.
- **Exportar**: botones HTML y JSON en Descubrir para guardar las recomendaciones,
  incluidos los artistas parecidos.
- **Escucha completa**: porcentaje medio escuchado y cuántas pistas se terminan.

Los contextos de playlist toman su nombre real: el plugin envía la lista de
playlists al arrancar y cada seis horas, y el servidor la cachea.

## Fuentes de letra

La letra llega primero de Spotatui y del respaldo LRCLIB del plugin. Si no hay
resultado, el servidor prueba otras fuentes públicas y cachea lo que encuentra:

| Fuente | Tipo | Notas |
|---|---|---|
| **LRCLIB** | sincronizada | Búsqueda con artista, título, álbum y duración. |
| **NetEase** | sincronizada | LRC traducido/rotulado; cobertura irregular. |
| **Genius** | texto | Búsqueda pública + lectura de la página; sin tiempos. Es no oficial. |
| **Lyrics.ovh** | texto | Sencilla, sobre todo catálogo mainstream. |

En **Ajustes → Fuente de letra** puedes elegir `Automática` o forzar una fuente;
el interruptor **Buscar letras externas** desactiva por completo las consultas
del servidor. Las letras de texto se muestran en un panel desplazable sin
resaltado; las sincronizadas mantienen karaoke y línea actual.

El botón **ES** (o el idioma elegido en **Traducir letra a**) traduce la letra
bajo demanda y conserva los tiempos, así que el karaoke sigue funcionando. El
texto solo se envía al pulsar el botón. El botón **Romaji** translitera la letra
a caracteres latinos (útil para japonés, coreano, ruso, etc.) sin perder los
tiempos de cada línea.

La cadena automática prioriza letras con tiempos. Si una fuente devuelve varias
coincidencias, la cabecera de la letra muestra **Coincidencia n/N** para cambiar
de resultado sin salir de la canción. Genius es una consulta no oficial a su
web: si cambia el HTML o bloquea la petición, la app simplemente continúa con la
siguiente fuente.

## Color y efectos
La portada se sirve a través del puente local (`/api/cover`) para poder leer sus
píxeles sin problemas de CORS. De ella se extrae una paleta: un acento, un
segundo tono y colores de ambiente para el fondo, las barras y la barra de
progreso. Si no hay portada o no se puede leer, se genera una paleta estable a
partir de la canción.

Los efectos se guían por:

- el **estado de reproducción** y el progreso real que envía Spotatui;
- cada **cambio de línea de letra**, que produce un pulso visible;
- la **portada**, que define color y ambiente de cada modo.

No es un espectro de audio real: es una animación musical coherente con la
canción. El proxy de portadas solo consulta hosts públicos y rechaza direcciones
locales o privadas.

## Tempo y energía

Cuando «Seguir el tempo» está activo, el visualizer pide a iTunes Search un
**preview público de 30 s**, lo decodifica con `ffmpeg` y estima el BPM con la
envolvente de ataques. El pulso se bloquea a ese tempo y la energía ajusta la
amplitud. El resultado se guarda en caché (`~/.cache/spotatui-visualizer/analysis.json`),
así que cada canción solo se analiza una vez.

- **Privacidad:** para buscar el preview se envían el artista y el título a
  `itunes.apple.com`. No se envía nada más. Desactiva «Seguir el tempo» si no
  quieres esa consulta.
- Si no hay preview, `ffmpeg` o coincidencia fiable, el BPM se omite y el pulso
  sigue funcionando con la letra y el progreso.
- El BPM es una **estimación**: puede confundir mitades o dobles del tempo.

## Portada de Spotify

El snapshot de reproducción de Spotatui puede no incluir una URL de portada.
En ese caso, el plugin busca la canción en Spotatui y toma la imagen del
resultado que coincide con el ID. Para otras fuentes usa `image_url` cuando la
fuente lo proporciona. Si ninguna API entrega una URL de imagen, el
visualizador muestra un mosaico de reemplazo.

## Letras

Spotatui sigue siendo la fuente principal. Si no encuentra letra, el plugin
intenta obtenerla de LRCLIB, un repositorio gratuito de letras sincronizadas.
La cabecera de la letra muestra el origen (`SPOTATUI`, `LRCLIB`, `NETEASE`,
`GENIUS` o `LYRICS.OVH`).

- **Karaoke por palabra:** si la fuente incluye tiempos por sílaba (LRC
  enriquecido con etiquetas `<mm:ss.xx>`), cada palabra se va rellenando con el
  color de la portada.
- **Sin tiempos por palabra:** la línea activa se rellena de forma proporcional
  entre su inicio y la siguiente línea, así que el karaoke sigue funcionando.
- **Desfase:** ajusta la letra ±2 s con el control de Ajustes o las teclas
  `[` y `]` (pasos de 0,1 s). Se guarda entre sesiones.

Si el plugin no encuentra nada, el servidor prueba **NetEase**, **Genius** y
**Lyrics.ovh** (ver «Fuentes de letra»). Las fuentes con tiempos mantienen el
karaoke; las de solo texto se muestran en un panel desplazable sin resaltado.


## Licencia

Este proyecto se distribuye bajo **GNU Affero General Public License v3.0 o
posterior** (`AGPL-3.0-or-later`). Consulta `LICENSE`.
