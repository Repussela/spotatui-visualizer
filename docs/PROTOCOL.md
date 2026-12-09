# Protocolo — plugin, página y servidor

Contrato de la versión `0.18.0`. Describe lo que el código acepta hoy, incluido
el token local, la configuración y las estadísticas.

## Alcance, transporte y autenticación

- **Transporte:** HTTP/1.1 sobre loopback (`127.0.0.1`), puerto por defecto
  `47621`.
- **Formato:** JSON UTF-8 en las APIs; imágenes binarias en `/api/cover`.
- **TLS:** no hay. El tráfico no sale del equipo.
- **Token:** todas las rutas `/api/*` lo exigen **salvo** `/api/health` y
  `/api/version`. También son públicos `/`, `/index.html`, `/app.js` y
  `/style.css`.
- **Cómo se envía el token:** cabecera `X-Visualizer-Token: <token>` o parámetro
  `?t=<token>`. El fallback `?t=` existe para elementos que no pueden enviar
  cabeceras, como `<img>`; el servidor lo acepta en cualquier ruta autorizada.
- **De dónde sale:** el servidor lo crea en
  `~/.cache/spotatui-visualizer/token` (permisos `0600`) si no existe. La página
  lo recibe inyectado en `<meta name="viz-token">`; el plugin lo lee del mismo
  archivo.
- **Sin token o con token incorrecto:** `401` con
  `{"error":"unauthorized"}`.
- **CORS:** el servidor no envía cabeceras CORS; la página se sirve desde el
  mismo origen.
- **Escritor esperado:** un único plugin. El servidor no identifica clientes.

No confundir `bridge_version = 1` (protocolo del plugin) con `version: "0.18.0"`
(versión de la aplicación) ni con `version: 2` del análisis.

## POST /api/state

El plugin envía el estado completo en cada publicación (cada segundo y ante
eventos). También se acepta `PUT /api/state` con el mismo cuerpo. No hay
actualizaciones parciales: el servidor reemplaza el estado entero.

### Cuerpo

| Campo | Tipo JSON | ¿Obligatorio en v1? | Qué envía el plugin | Tratamiento del servidor |
|---|---|---|---|---|
| `bridge_version` | número entero | **Sí** | `1` | Si falta o su valor no es igual a `1`, responde `400`. La comprobación es de igualdad, no de tipo. |
| `track` | objeto o `null` | No (nullable) | Objeto de pista o `null` | Si no es objeto, lo guarda como `null`. |
| `is_playing` | booleano | No | `true`/`false`; `false` si no hay reproducción | Se guarda tal cual. La página lo interpreta como booleano. |
| `progress_ms` | número entero (ms) | No | Posición actual, o `0` | Se guarda tal cual. |
| `duration_ms` | número entero (ms) | No | Duración de la pista, o `0` | Se guarda tal cual. Es un duplicado de `track.duration_ms`. |
| `lyrics` | objeto | No | Objeto de letra (ver abajo) | Si no es objeto, lo sustituye por `{status:"not_started",synced:false,lines:[]}`. |
| `volume_percent` | número o `null` | No | Volumen actual 0–100 | Se guarda tal cual; el reproductor lo muestra. |
| `shuffle` | booleano | No | `true`/`false` | Se guarda tal cual. |
| `repeat_mode` | string | No | `off`, `track`, `context` | Se guarda tal cual. |
| `device` | objeto o `null` | No | `{id,name,kind,is_active,volume_percent}` | Se guarda tal cual; el reproductor muestra el nombre. |
| `updated_at_ms` | número entero (ms) | No | **No lo envía** | El servidor lo sobrescribe con la hora de recepción (epoch ms). |

El servidor solo valida el sobre: token, tipo de cuerpo, `bridge_version`,
`track` y `lyrics`. **No** valida los tipos de `is_playing`, `progress_ms`,
`duration_ms` ni de los campos internos de la pista o de la letra. El contrato
de abajo es lo que produce el plugin y lo que la página sabe consumir.

### Objeto `track`

| Campo | Tipo | ¿Puede faltar / ser nulo? | Origen en el plugin | Uso en la página |
|---|---|---|---|---|
| `uri` | string | Sí | `track.uri` | Clave de pista para detectar cambios, animación y desfase por canción. |
| `id` | string | Sí | `track.id` | Emparejar el resultado de búsqueda de portada. |
| `title` | string | Sí | `track.name` | Título; si falta, muestra el texto de espera. |
| `artists` | array de strings | Sí | `track.artists or {}` | Se une con ` · `; el primer elemento se usa para el análisis. |
| `album` | string | Sí | `track.album or ""` | Línea secundaria. |
| `duration_ms` | número entero (ms) | Sí | `track.duration_ms or 0` | Se copia además al `duration_ms` superior. |
| `track_number` | número entero | Sí | `track.track_number or 0` | Orden en el disco actual. |
| `album_id` | string | Sí | `track.album_id` | Emparejar con el disco de la biblioteca. |
| `is_local` | booleano | Sí | `track.is_local == true` | Desactiva el botón de reproducir para pistas locales. |
| `is_live` | booleano | Sí | `pb.is_live == true` | Etiqueta «EN DIRECTO». |
| `cover_url` | string o `null` | Sí | `track.image_url` o resultado de búsqueda | `<img>` y proxy de paleta. Puede llegar `null` y resolverse después. |

### Objeto `lyrics`

| Campo | Tipo | ¿Puede faltar? | Valores observados | Uso |
|---|---|---|---|---|
| `status` | string | Sí | `not_started`, `loading`, `found`, `not_found`; también el `status` que devuelva Spotatui | Mensaje de espera o de ausencia. |
| `synced` | booleano | Sí | `true`/`false` | Activa karaoke por línea/palabra; si es `false`, muestra tiempos aproximados. |
| `lines` | array de objetos | Sí | `[]` o líneas | Contenido de la letra. |
| `source` | string | Sí | `spotatui`, `lrclib`, `none`; puede faltar tras reiniciar la pista | Etiqueta de origen en la cabecera. |

Cada elemento de `lines`:

| Campo | Tipo | ¿Puede faltar? | Descripción |
|---|---|---|---|
| `time_ms` | número entero (ms) | No | Inicio de la línea. Las líneas planas obtenidas de LRCLIB usan `0`; una línea de Spotatui puede traer otro valor. |
| `text` | string | No | Texto de la línea. |
| `words` | array de objetos | Sí | Solo en LRC enriquecido con etiquetas `<mm:ss.xx>` y al menos dos palabras marcadas. |
| `words[].time_ms` | número entero (ms) | No | Inicio de la palabra. |
| `words[].text` | string | No | Texto de la palabra, con su espaciado. |

### Ejemplo

```json
{
  "bridge_version": 1,
  "track": {
    "uri": "spotify:track:abc",
    "id": "abc",
    "title": "The Nights",
    "artists": ["Avicii"],
    "album": "Stories",
    "duration_ms": 210000,
    "is_live": false,
    "cover_url": "https://i.scdn.co/image/..."
  },
  "is_playing": true,
  "progress_ms": 12000,
  "duration_ms": 210000,
  "lyrics": {
    "status": "found",
    "synced": true,
    "source": "lrclib",
    "lines": [
      { "time_ms": 10000, "text": "Once upon a younger year" }
    ]
  }
}
```

### Tamaños máximos

| Elemento | Límite real |
|---|---|
| Cuerpo del POST/PUT de estado | `Content-Length` > 0 y ≤ **1 000 000 bytes**. Si es 0, negativo, ausente o mayor, responde `400`. |
| Codificación del cuerpo | Debe ser JSON válido y un objeto (no array, string o número). |
| Campos individuales | Sin límite propio; todos comparten el megabyte del cuerpo. |
| `lines` / `words` | Sin límite de número; un exceso solo choca con el límite del cuerpo. |
| `Transfer-Encoding: chunked` | No se soporta; el servidor lee según `Content-Length`. |

### Respuestas

| Situación | Estado | Cuerpo |
|---|---|---|
| Estado aceptado | `200` | `{"ok":true,"commands":[…]}`; las órdenes pendientes se entregan una sola vez |
| Token ausente o incorrecto | `401` | `{"error":"unauthorized"}` |
| `Content-Length` ausente, ≤ 0 o > 1 000 000 | `400` | `{"error":"invalid body length"}` |
| `Content-Length` no numérico | `400` | `{"error":"<mensaje de conversión de entero>"}` |
| JSON inválido | `400` | `{"error":"<mensaje del decodificador>"}` |
| Cuerpo no es objeto o `bridge_version` distinto de `1` | `400` | `{"error":"unsupported bridge payload"}` |
| Ruta distinta de `/api/state` (con token válido) | `404` | `{"error":"not found"}` |

Todas las respuestas JSON llevan `Content-Type: application/json; charset=utf-8`
y `Cache-Control: no-store`. Reenviar el mismo cuerpo deja el mismo estado,
salvo `updated_at_ms`.

## GET /api/state

Requiere token. Devuelve el último estado recibido, los dos campos calculados y
la última cola/disco (`player`). Responde `200` aunque no se haya recibido nunca
un POST.

```json
{
  "state": {
    "bridge_version": 1,
    "track": { "...": "..." },
    "is_playing": true,
    "progress_ms": 12345,
    "duration_ms": 210000,
    "lyrics": { "status": "found", "synced": true, "lines": [] },
    "updated_at_ms": 1760000000000,
    "bridge_connected": true
  },
  "server_time_ms": 1760000000123,
  "player": {
    "queue": {"current": {"...": "..."}, "items": []},
    "album": {"name": "The Album", "tracks": []},
    "updated_at_ms": 1760000000000
  }
}
```

| Campo | Tipo | Origen | Significado |
|---|---|---|---|
| `state` | objeto | `STATE` + cálculo | Copia del último estado aceptado. |
| `state.bridge_version` | número | POST | Solo aparece si el plugin lo envió; el estado inicial no lo tiene. |
| `state.updated_at_ms` | número (epoch ms) | Servidor | Momento de recepción del último POST. |
| `state.bridge_connected` | booleano | Servidor | `true` si `now - updated_at_ms < 3000`. No se guarda en `STATE`; se calcula por respuesta. |
| `server_time_ms` | número (epoch ms) | Servidor | Reloj del servidor. La página actual **no** lo usa: extrapola con `updated_at_ms` y el reloj local, con corrección de deriva. |
| `player` | objeto o `null` | `POST /api/player` | Última cola y disco actual, o `null` si aún no se han pedido. |

El estado inicial, antes de cualquier POST, es:

```json
{
  "track": null,
  "is_playing": false,
  "progress_ms": 0,
  "duration_ms": 0,
  "lyrics": { "status": "not_started", "synced": false, "lines": [] },
  "updated_at_ms": 0
}
```

`Cache-Control: no-store`. La página consulta cada 180 ms.

## GET /api/config y PUT/POST /api/config

Requiere token. La configuración se guarda en
`~/.config/spotatui-visualizer/config.json` (o bajo `XDG_CONFIG_HOME` si es una
ruta absoluta).

### Configuración por defecto

```json
{
  "mode": "cover",
  "lyricLines": 8,
  "showLyrics": true,
  "effects": true,
  "intensity": 70,
  "offsetMs": 0,
  "tempo": true,
  "externalLyrics": true,
  "lyricsSource": "auto",
  "translateTarget": "es",
  "fontFamily": "inter",
  "fontScale": 1.0,
  "flowVideo": true,
  "offsets": {}
}
```

| Campo | Tipo | Validación / límite | Significado |
|---|---|---|---|
| `mode` | string | Debe estar en `MODES`: `cover`, `karaoke`, `visualizer`, `cinematic`, `minimal`, `stats`, `discover`, `player`, `bilingual`, `graph`, `flow` | Modo guardado. |
| `lyricLines` | entero | 3..14 | Líneas visibles de letra. |
| `showLyrics` | booleano | Solo se acepta si es booleano | Mostrar el panel de letra. |
| `effects` | booleano | Solo se acepta si es booleano | Efectos visuales. |
| `intensity` | entero | 0..100 | Intensidad de los efectos. |
| `offsetMs` | entero | −2000..2000 | Desfase global de letra, en ms. |
| `tempo` | booleano | Solo se acepta si es booleano | Usar el BPM para el pulso. |
| `externalLyrics` | booleano | Solo se acepta si es booleano | Permitir fuentes de letra del servidor. |
| `lyricsSource` | string | `auto`, `lrclib`, `netease`, `genius`, `lyrics.ovh` | Fuente preferida de letra. |
| `translateTarget` | string | `es`, `en`, `fr`, `de`, `it`, `pt`, `ja`, `ko`, `ru`, `zh` | Idioma del botón de traducción. |
| `fontFamily` | string | `inter`, `system`, `humanist`, `rounded`, `serif`, `mono` | Familia tipográfica de la interfaz. |
| `fontScale` | número | 0.8–1.4 | Multiplicador de la tipografía; la base ya se adapta al ancho. |
| `flowVideo` | booleano | Solo se acepta si es booleano | Buscar vídeo de YouTube de fondo en el modo Flow. |
| `offsets` | objeto | Máximo 500 entradas; clave string ≤ 200 caracteres; valor entero −2000..2000 | Desfase por canción, con `uri` (o título) como clave. |

Los valores desconocidos se descartan. Los números se convierten a entero y se
recortan al rango; los booleanos que no sean booleanos se ignoran. Un `mode`
desconocido vuelve a `cover`.

### GET

```json
{
  "config": { "mode": "cover", "lyricLines": 8, "...": "..." },
  "stored": true
}
```

`stored` es `false` si el archivo no existe o no se puede leer/parsear. En ese
caso se devuelven los valores por defecto, pero no se crea el archivo hasta que
el cliente guarde.

### PUT o POST

Cuerpo con la configuración completa; máximo **200 000 bytes**. Responde
`{"config": <config saneada>}`. El archivo se escribe de forma atómica con un
temporal `.tmp` y `replace`.

| Situación | Estado | Cuerpo |
|---|---|---|
| Configuración guardada | `200` | `{"config":{...}}` |
| Token ausente o incorrecto | `401` | `{"error":"unauthorized"}` |
| Cuerpo vacío, demasiado grande o JSON inválido | `400` | `{"error":"..."}` |

## POST /api/context-names

Requiere token. El plugin envía el mapa `spotify:playlist:<id> → nombre` para que
las estadísticas muestren nombres reales de playlists.

```json
{ "names": { "spotify:playlist:37i9dQZF1DXcBWIGoYBM5M": "Today's Top Hits" } }
```

Se guardan como máximo 5000 entradas; claves y valores se recortan a 300
caracteres. Responde `{"ok":true,"names":<n>}`; un cuerpo sin `names` objeto es
`400`. El archivo vive en `~/.cache/spotatui-visualizer/context-names.json`.

## GET /api/art

Requiere token (cabecera o `?t=`). Resuelve una carátula para las estadísticas.

| Parámetro | Valores | Obligatorio |
|---|---|---|
| `type` | `track`, `album`, `artist` | No (`track`) |
| `name` | título, álbum o artista | Sí |
| `artist` | artista para desambiguar | No |

Responde `302` hacia una imagen pública de 600×600, o un PNG transparente 1×1
con `200` cuando no hay coincidencia. Los artistas usan la foto real de Deezer
(`picture_xl`); las pistas y álbumes se buscan primero en iTunes y, si no hay
coincidencia, en Deezer (habitual en sellos pequeños). Los aciertos se cachean
un mes y las ausencias una hora en `~/.cache/spotatui-visualizer/art.json`; los
fallos de red no se cachean.

## GET /api/insights/related

Requiere token. Devuelve artistas parecidos a los más escuchados del periodo,
usando la API pública de Deezer (el plugin no expone los relacionados de
Spotify). Es un endpoint aparte para que la red nunca retrase `/api/insights`.

| Parámetro | Valores | Por defecto |
|---|---|---|
| `period` | `7d`, `30d`, `month`, `year`, `all` | `30d` |

Toma hasta cinco artistas del top y devuelve como máximo diez resultados,
intercalados y sin duplicados:

```json
{
  "period": "30d",
  "seeds": ["Diego 900", "Drake"],
  "available": true,
  "related": [
    {"name": "L'haine", "image_url": "https://…", "seed": "Diego 900"}
  ]
}
```

`available` es `false` y `related` vacío si Deezer no responde o no hay
coincidencias. Periodo desconocido → `400`. Cada semilla se cachea un mes en
`~/.cache/spotatui-visualizer/related.json`; los fallos de red no se cachean.

## GET /api/insights/export

Requiere token. Mismo payload que `/api/insights`, pero como descarga.

| Parámetro | Valores | Por defecto |
|---|---|---|
| `period` | `7d`, `30d`, `month`, `year`, `all` | `30d` |
| `format` | `html`, `json` | `html` |

Responde con `Content-Disposition: attachment` y nombre
`spotatui-descubrir-<period>.<format>`. El payload incluye también
`recommendations.related` (artistas parecidos cacheados) cuando hay red.
Periodo o formato desconocido → `400`.

## POST /api/context-images

Requiere token. El plugin envía `{"images": {"spotify:playlist:<id>": "https://…"}}`
con las portadas de sus playlists. Solo se aceptan URLs `http(s)`; se cachean en
`~/.cache/spotatui-visualizer/context-images.json` y se usan como
`image_url` en los contextos de `/api/insights`.

## POST /api/command

Requiere token. Encola una orden de reproducción para que el plugin la recoja en
su siguiente `POST /api/state` (el servidor se la devuelve en `commands`).

```json
{ "action": "play" }
{ "action": "seek", "position_ms": 60000 }
{ "action": "volume", "percent": 42 }
{ "action": "shuffle", "on": true }
{ "action": "repeat", "mode": "context" }
{ "action": "play_uri", "uri": "spotify:track:..." }
{ "action": "transfer", "device_id": "…", "device_name": "Cocina" }
```

Acciones admitidas: `play`, `pause`, `next`, `previous`, `seek`, `volume`,
`shuffle`, `repeat`, `play_uri`, `transfer` y `refresh_player`. `position_ms` se
recorta a 0–86 400 000, `percent` a 0–100, `on` debe ser booleano, `mode` debe
ser `off`, `context` o `track`, `uri` debe empezar por `spotify:` sin espacios y
`device_id` debe ser un identificador no vacío. `transfer` mueve la
reproducción al dispositivo elegido sin cambiar el dispositivo guardado en
Spotatui. Las órdenes
caducan a los 20 s y se guardan como máximo 32. Respuesta:
`{"ok":true,"queued":<n>}`; acción o parámetros inválidos → `400`.

La orden **no** cambia de dispositivo: el plugin ejecuta `spotatui.play/pause/…`
sobre el dispositivo activo.

## POST /api/player

Requiere token. El plugin envía la cola y el disco actual, ya normalizados:

```json
{
  "queue": {
    "current": {"uri": "spotify:track:…", "title": "…", "artists": ["…"]},
    "items": [{"uri": "spotify:track:…", "title": "…"}]
  },
  "album": {
    "id": "…", "name": "…", "image_url": "https://…",
    "tracks": [{"uri": "spotify:track:…", "title": "…", "track_number": 1}]
  },
  "devices": [
    {"id": "…", "name": "Cocina", "kind": "speaker", "is_active": true, "volume_percent": 40}
  ]
}
```

Se limita a 100 pistas por lista, 50 dispositivos y se recortan los textos. El resultado se
adjunta como `player` en `GET /api/state` con `updated_at_ms`. Respuesta:
`{"ok":true,"queue":<n>,"album_tracks":<n>}`; un cuerpo que no sea objeto → `400`.

## Importación del historial de Spotify

Requiere token. El navegador envía los archivos en crudo al servidor local; no
se suben a Internet.

### POST /api/import/upload

Cuerpo binario (`application/octet-stream`) y cabecera `X-File-Name` con el
nombre URL-encoded. Acepta `.json` y `.zip`, hasta 200 MB por archivo y 500 MB
por sesión. La primera llamada crea una sesión y devuelve
`{"ok":true,"session":"<32 hex>","files":1}`; las siguientes pueden reutilizarla
con `?session=…`. Las sesiones se borran a las 24 horas.

### GET /api/import/preview?session=…

Parsea el historial y devuelve:

```json
{
  "files": [{"name": "Streaming_History_Audio_2026.json", "entries": 812, "bytes": 123456}],
  "total": 812,
  "importable": 790,
  "duplicates": 22,
  "music": 750,
  "episodes": 62,
  "total_ms": 123456789,
  "first": "2026-01-01T…",
  "last": "2026-12-01T…",
  "unique_tracks": 420,
  "unique_artists": 180
}
```

`importable` descuenta las filas ya presentes y los duplicados dentro de los
propios archivos. No modifica la base de datos.

### POST /api/import/commit

```json
{ "session": "…" }
```

Inserta las filas nuevas con la misma deduplicación que el historial de
Spotatui y responde con `imported`, `duplicates`, `total`, `music`, `episodes`,
`total_ms` y el rango de fechas. Elimina la sesión temporal.

### POST /api/import/cancel

`{ "session": "…" }` elimina la sesión sin importar nada.

## GET /api/stats

Requiere token. Índice y agregados del historial local de Spotatui.

### Parámetros

| Parámetro | Tipo | Obligatorio | Valores | Por defecto |
|---|---|---|---|---|
| `period` | string | No | `7d`, `30d`, `month`, `year`, `all` | `30d` |

`7d` cubre hoy y los 6 días locales anteriores; `30d`, hoy y los 29 anteriores;
`month` y `year`, el mes/año natural actual; `all`, todo el historial. Los
límites se calculan en la zona horaria local de la máquina.

### Respuesta `200`

```json
{
  "period": "30d",
  "summary": {
    "total_ms": 0,
    "qualified_count": 0,
    "unique_tracks": 0,
    "unique_artists": 0,
    "top_tracks": [{ "name": "…", "artists": ["…"], "plays": 3, "ms": 600000 }],
    "top_artists": [{ "name": "…", "artists": [], "plays": 3, "ms": 600000 }],
    "top_albums": [{ "name": "…", "artists": ["…"], "plays": 3, "ms": 600000 }],
    "hours": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    "weekdays": [0, 0, 0, 0, 0, 0, 0],
    "day_streak": 0,
    "max_streak": 0,
    "skip_rate": 0.0,
    "first_play": null,
    "last_play": null
  },
  "daily": [{ "date": "2026-11-27", "ms": 0, "plays": 0 }]
}
```

| Campo | Tipo | Significado |
|---|---|---|
| `summary.total_ms` | entero | Milisegundos escuchados en el periodo (incluye episodios). |
| `summary.qualified_count` | entero | Escuchas marcadas como `qualified` por el historial. |
| `summary.unique_tracks` | entero | Pistas únicas (título + artistas normalizados), sin episodios. |
| `summary.unique_artists` | entero | Artistas únicos, sin episodios. |
| `summary.top_tracks` | array | Hasta 10 pistas por milisegundos y reproducciones; incluye `name`, `artists`, `plays`, `ms`. |
| `summary.top_artists` | array | Hasta 10 artistas; `artists` va vacío. |
| `summary.top_albums` | array | Hasta 10 álbumes con álbum no vacío. |
| `summary.hours` | array de 24 enteros | Reproducciones por hora local (0–23). |
| `summary.weekdays` | array de 7 enteros | Reproducciones por día local (0 = lunes). |
| `summary.day_streak` | entero | Días consecutivos con escucha, contando desde hoy o ayer. |
| `summary.max_streak` | entero | Racha máxima de todo el historial. |
| `summary.skip_rate` | número 0..1 | Proporción de pistas con `listened_ms < 50 %` de `duration_ms`. |
| `summary.first_play` / `last_play` | string ISO o `null` | Primera/última escucha del periodo, en hora local con offset. |
| `daily` | array | Un elemento por día con `date` (`YYYY-MM-DD`), `ms` y `plays`; los huecos se rellenan con ceros. |

Los episodios cuentan para tiempo total, reproducciones, horas, días y serie
diaria, pero se excluyen de los rankings musicales, `unique_tracks`,
`unique_artists` y `skip_rate`. La serie diaria de `all` empieza en el primer
día con datos.

### Efectos secundarios y errores

La petición ejecuta `stats.refresh()`: lee solo los bytes nuevos de
`$XDG_STATE_HOME/spotatui/history/listens.jsonl` (o
`~/.local/state/spotatui/history/listens.jsonl`), actualiza
`$XDG_CACHE_HOME/spotatui-visualizer/stats.sqlite` (o
`~/.cache/spotatui-visualizer/stats.sqlite`) y responde. No hace peticiones
externas.

| Situación | Estado | Cuerpo |
|---|---|---|
| Periodo no soportado | `400` | `{"error":"unsupported period"}` |
| Error al leer/consultar | `500` | `{"error":"<mensaje>"}` |
| Token ausente o incorrecto | `401` | `{"error":"unauthorized"}` |

## GET /api/lyrics

Requiere token. Busca letra fuera del plugin cuando Spotatui no la encuentra.

| Parámetro | Obligatorio | Valores / límite |
|---|---|---|
| `artist` | Sí | Texto, máximo 200 caracteres |
| `title` | Sí | Texto, máximo 200 caracteres |
| `album` | No | Texto, máximo 200 caracteres |
| `duration_ms` | No | Entero en milisegundos |
| `source` | No | `auto`, `lrclib`, `netease`, `genius`, `lyrics.ovh` |
| `match` | No | Índice 0–20 de la coincidencia; por defecto `0` |

`auto` prueba en orden LRCLIB, NetEase, Genius y Lyrics.ovh; las fuentes con
tiempos van primero. Responde `{"available":false}` si no hay coincidencia, o:

```json
{
  "available": true,
  "source": "genius",
  "url": "https://genius.com/…",
  "synced": false,
  "match": 0,
  "matches": [
    {"title": "…", "artists": "…", "url": "https://…"}
  ],
  "lines": [{"time_ms": 0, "text": "…"}]
}
```

`matches` contiene hasta cinco candidatos de la fuente elegida; la página ofrece
un botón **Coincidencia n/N** para pedir otro índice. `match` fuera de 0–20 →
`400`.

Los aciertos se cachean un mes y las ausencias una hora en
`~/.cache/spotatui-visualizer/lyrics.json`. Falta `artist` o `title` → `400`;
fuente desconocida → `400`. El plugin no necesita cambios para esta ruta: la
página la pide solo cuando el estado del plugin llega como `not_found`.

## POST /api/transliterate

Requiere token. Translitera la letra visible a caracteres latinos mediante el
modo `dt=rm` de Google Translate. Se usa línea a línea para no romper los
tiempos.

```json
{ "lines": ["君の名前を呼ぶよ", "夜が明けるまで"] }
```

Responde `{"available":true,"target":"romaji","lines":["Kimi no namae o yobu yo","Yogaakeru made"]}`
o `{"available":false}`. Máximo 600 líneas de 500 caracteres. Las cabeceras de
sección, líneas vacías y `♪` se mantienen intactas.

## POST /api/translate

Requiere token. Traduce la letra visible bajo demanda (no se ejecuta de forma
automática). Usa el endpoint público de Google Translate con el texto de cada
línea; si el proveedor cambia el número de líneas, reintenta línea a línea para
conservar los tiempos.

```json
{ "target": "es", "lines": ["Hello, it's me", "I was wondering"] }
```

Responde `{"available":true,"target":"es","lines":["hola soy yo","Me preguntaba"]}`
o `{"available":false}`. `lines` debe ser un array no vacío de hasta 600 strings
de 500 caracteres; `target` debe ser uno de los idiomas admitidos. Un cuerpo
inválido → `400`.

## GET /api/graph

Requiere token. Devuelve el grafo local para el modo Mapa.

| Parámetro | Valores | Por defecto |
|---|---|---|
| `period` | `7d`, `30d`, `month`, `year`, `all` | `30d` |

```json
{
  "period": "30d",
  "nodes": [
    {"id": "artist:diego 900", "type": "artist", "label": "Diego 900", "plays": 316, "ms": 1}
  ],
  "edges": [
    {"source": "artist:diego 900", "target": "track:…", "kind": "track", "weight": 15}
  ]
}
```

Los nodos son artistas, álbumes, pistas y contextos con los mejores datos del
periodo. Las aristas son relaciones ya guardadas en SQLite (artista–pista,
artista–álbum, artistas que suenan juntos y contexto–artista). Las pistas y
artistas recomendados llevan `recommended: true` y `reason`. Periodo
desconocido → `400`.

## GET /api/graph/related

Requiere token. Devuelve artistas relacionados con los más escuchados del
periodo para añadirlos al mapa sin bloquear el grafo local. Usa Deezer, con
caché en disco; sin red responde listas vacías y `available: false`.

| Parámetro | Valores | Por defecto |
|---|---|---|
| `period` | `7d`, `30d`, `month`, `year`, `all` | `30d` |

```json
{
  "period": "30d",
  "seeds": ["Diego 900", "Nsqk"],
  "available": true,
  "nodes": [
    {"id": "artist:l'haine", "type": "artist", "label": "L'haine", "recommended": true, "seed": "Diego 900", "reason": "Relacionado con Diego 900"}
  ],
  "edges": [
    {"source": "artist:diego 900", "target": "artist:l'haine", "kind": "related", "weight": 1}
  ]
}
```

## GET /api/video

Requiere token. Busca el primer vídeo de YouTube para `"<artist> <title> lyrics"`
y devuelve candidatos para el fondo silenciado del modo Flow. No descarga ni
reproduce el vídeo; la página incrusta `youtube-nocookie.com` con `mute=1`.

| Parámetro | Obligatorio | Límite |
|---|---|---|
| `artist` | No | 200 caracteres |
| `title` | Sí | 200 caracteres |

```json
{
  "available": true,
  "video": {
    "id": "…",
    "query": "Artist Title lyrics",
    "url": "https://www.youtube.com/watch?v=…",
    "embed_url": "https://www.youtube-nocookie.com/embed/…?autoplay=1&mute=1…",
    "thumbnail_url": "https://i.ytimg.com/vi/…/hqdefault.jpg",
    "candidates": [{"id": "…", "embed_url": "…", "thumbnail_url": "…"}]
  }
}
```

Sin resultados → `{"available": false, "video": null}`. Falta `title` → `400`.
El resultado se cachea 30 días y los fallos 1 hora.

## GET /api/insights

Requiere token. Insights y recomendaciones locales sobre el histograma de
escuchas (no usa servicios externos).

| Parámetro | Valores | Por defecto |
|---|---|---|
| `period` | `7d`, `30d`, `month`, `year`, `all` | `30d` |

Devuelve `overview` (contextos escuchados, fuentes, tasa de escucha completa) y
`recommendations` (`rediscover`, `deep_cuts`, `new_artists`, `together`).
`rediscover` es histórico: no se limita al periodo. Periodo desconocido → `400`.

## GET /api/recap

Requiere token. Calcula el recap del periodo con `recap.build()`.

| Parámetro | Valores | Por defecto |
|---|---|---|
| `period` | `year`, `all`, `30d`, `7d` | `year` |

`year` cubre el año natural actual en hora local. Devuelve totales, top 5/10,
día/hora/mes más activos, rachas con fechas, artistas nuevos, `on_this_day`
(mismo día de hasta 5 años anteriores) y `skip_rate`. Con historial vacío
devuelve ceros y listas vacías, no un error.

| Situación | Estado |
|---|---|
| Periodo desconocido | `400` |
| Error de datos | `500` |

## GET /api/achievements

Requiere token. Devuelve solo los logros desbloqueados, sin duplicados:

```json
{ "achievements": [
  { "id": "plays_100", "title": "100 escuchas",
    "description": "Has escuchado 100 canciones.", "unlocked_at": "2026-11-21" }
] }
```

Umbrales actuales: primera escucha, 100/1000/10000 escuchas, 10/50/100 artistas,
racha de 7/30 días, 10 h/100 h/1000 h y artista nuevo hoy.

## GET /api/recap/export

Requiere token. Devuelve el recap como descarga.

| Parámetro | Valores | Por defecto |
|---|---|---|
| `period` | `year`, `all`, `30d`, `7d` | `year` |
| `format` | `html`, `json` | `html` |

Responde con `Content-Disposition: attachment; filename="spotatui-recap-<period>.<format>"`.
El HTML es autónomo (CSS en línea, sin scripts) y escapa todo el texto del
historial. Formato desconocido → `400`; periodo desconocido → `400`.

## GET /api/cover

Requiere token (cabecera o `?t=`). Proxy de imágenes para poder leer píxeles
desde el canvas.

### Parámetros

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `url` | string | **Sí** | URL absoluta de la imagen, codificada con `encodeURIComponent`. Si contiene `&`, debe ir percent-encoded. |

### Validaciones

1. Esquema `http` o `https` y hostname presente.
2. `netguard` rechaza redirecciones y respuestas distintas de `200`.
3. Tras conectar, la IP del peer debe ser pública (no loopback, privada,
   link-local, multicast, reservada ni no especificada).
4. `Content-Type` debe empezar por `image/`.
5. Máximo 8 MiB (se leen 8 MiB + 1 byte).
6. Timeout de 8 s.
7. `User-Agent: SpotatuiVisualizer/2` y `Accept: */*`.

### Respuestas

| Situación | Estado | Cuerpo |
|---|---|---|
| Imagen obtenida | `200` | Bytes; `Content-Type` del origen; `Cache-Control: public, max-age=3600`. |
| Token ausente o incorrecto | `401` | `{"error":"unauthorized"}` |
| Falta `url` | `400` | `{"error":"missing url"}` |
| URL inválida, host no público, redirección, tipo no imagen, demasiado grande, error de red o timeout | `404` | `{"error":"cover unavailable"}` |

Caché en memoria: 32 entradas, TTL de 1 h, expulsión de la más antigua. No se
escribe en disco desde el servidor.

## GET /api/analysis

Requiere token. Análisis opcional de una pista; puede tardar varios segundos y
hace peticiones salientes. Los análisis se serializan con un lock.

### Parámetros

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `artist` | string | **Sí** (no vacío tras `strip`) | Primer artista. |
| `title` | string | **Sí** (no vacío tras `strip`) | Título de la pista. |
| `duration_ms` | entero (ms) | No | Si falta o no es entero, se usa `0`. Sirve para descartar coincidencias con más de 20 s de diferencia y para la clave de caché. |

### Respuesta `200`

| Campo | Tipo | Significado |
|---|---|---|
| `version` | número entero | Versión del esquema de análisis; actualmente `2`. |
| `bpm` | número | Tempo estimado, redondeado a 1 decimal. `0.0` si la confianza es menor que `0.15`. |
| `confidence` | número 0..1 | Confianza del BPM. |
| `energy` | número 0..1 | RMS normalizado y recortado a 1. |
| `brightness` | número 0..1 | Centroide espectral normalizado. |
| `key` | string o `null` | Tonalidad, p. ej. `"A minor"`. `null` si la confianza es menor que `0.08`. |
| `key_confidence` | número 0..1 | Confianza de la tonalidad. |
| `analyzed_at` | número (epoch s) | Momento del análisis. |
| `source` | string | Siempre `"itunes-preview"` en esta versión. |

### Red y errores

La búsqueda usa `netguard`: sin redirecciones, solo `200`, IP final pública,
timeout de 8 s y máximo 2 MiB para la respuesta JSON. El preview se limita a
6 MiB y debe ser `audio/*`, `video/*` o `application/octet-stream`; el host debe
terminar en `.apple.com`. `ffmpeg` tiene un timeout de 30 s.

| Situación | Estado | Cuerpo |
|---|---|---|
| Token ausente o incorrecto | `401` | `{"error":"unauthorized"}` |
| Falta `artist` o `title` | `400` | `{"error":"missing artist or title"}` |
| Sin coincidencia, sin preview, sin `ffmpeg`, redirección o audio no decodificable | `200` | `{"available":false,"bpm":0}` |

La ausencia no es un error: `available:false` evita ruido en la consola del navegador. No hay endpoint para forzar un reanálisis ni
para borrar la caché.

### Caché

- Clave: `artista|título|segundos`, con artista y título normalizados (minúsculas
  y sin acentos) y la duración redondeada a segundos.
- Memoria: sin límite explícito de entradas.
- Disco: `$XDG_CACHE_HOME/spotatui-visualizer/analysis.json` o
  `~/.cache/spotatui-visualizer/analysis.json`; máximo 500 entradas.
- Vigencia: 30 días. Al superar 500, se eliminan las de `analyzed_at` más
  antiguo.

## GET /api/health y GET /api/version

Son públicos y sirven para diagnóstico.

```json
// /api/health
{ "ok": true, "uptime_s": 12.3, "version": "0.18.0" }

// /api/version
{ "version": "0.18.0", "bridge_version": 1, "token_required": true }
```

`uptime_s` se redondea a un decimal. `/api/version` no negocia versiones: solo
publica la versión actual y la del puente.

## Evolución compatible (aditiva)

Reglas para añadir campos sin romper clientes viejos:

1. **Mantener `bridge_version = 1`.** La versión sube solo si hay un cambio
   incompatible.
2. **Añadir campos opcionales**, nunca obligatorios. Un cliente antiguo debe
   poder ignorarlos; uno nuevo debe tolerar que falten y aplicar un valor por
   defecto.
3. **No cambiar el tipo ni el significado** de un campo existente. Tampoco
   reutilizar un nombre para otra cosa.
4. **Los consumidores ignoran lo desconocido.** La página ya lo hace con campos
   nuevos. En el estado, el servidor conserva los campos desconocidos de nivel
   superior porque reemplaza `STATE` por el objeto recibido; no conviene
   depender de ese eco. En la **configuración** ocurre lo contrario: las claves
   desconocidas se descartan. Cualquier campo nuevo de configuración debe
   añadirse a `DEFAULT_CONFIG` y a `_sanitize_config()` en `server.py`.
5. **Valores nuevos en enums existentes** (por ejemplo, otro `lyrics.status`)
   deben ser tolerados: la página trata cualquier estado distinto de `loading` o
   `not_started` sin líneas como «no hay letra».
6. **Modos nuevos:** añadir el id al array `MODES` de `app.js` **y** al conjunto
   `MODES` de `server.py`; si falta en el servidor, la configuración lo
   reemplaza por `cover`.
7. **Endpoints nuevos:** añadirlos después de `_require_token` para que hereden
   la autenticación; documentarlos y probarlos. La página puede detectar su
   ausencia por `404`.
8. **`version` de `/api/analysis` es independiente.** Si cambia la forma de esa
   respuesta, se sube ese `version`; no se toca `bridge_version`.
9. **Pruebas:** añadir un caso en `tests/test_server.py` o `tests/test_stats.py`
   que cubra el campo, la ruta o el modo nuevo.

### Qué cambiaría en una versión 2

`v1` no negocia: el servidor rechaza cualquier `bridge_version` distinta de `1`
con `400`. `/api/version` publica `bridge_version: 1`, pero no permite elegir.
Una v2 solo tendría sentido para cambios incompatibles, por ejemplo:

- exigir campos nuevos o validar estrictamente todos los tipos;
- cambiar nombres, unidades o semántica de campos existentes;
- cambiar el esquema de autenticación (otro header, tokens por cliente, TLS);
- pasar de polling a push (SSE/WebSocket) o separar la letra en su propio
  endpoint;
- soportar varios clientes/sesiones o varios estados a la vez;
- cambiar el transporte del cuerpo (por ejemplo, binario o multipart).

El despliegue seguro sería: **primero** un servidor que acepte `1` y `2` a la
vez, después el plugin nuevo, y finalmente retirar `1`. Un plugin v1 contra un
servidor v2 (o al revés) no debe asumirse compatible. La existencia de
`/api/version` permitiría a un cliente detectar capacidades antes de enviar,
pero hoy el servidor solo acepta la versión 1.
