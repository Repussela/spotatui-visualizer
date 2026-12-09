# Roadmap — Spotatui Visualizer

Compañero visual de Spotatui para pantallas horizontales (5″ y 11″). No
reproduce audio ni sustituye a Spotatui: recibe metadatos, letras y portada, y
anima a partir de ellos.

## Principios

- **Local primero**: todo escucha en `127.0.0.1`; nada sale del equipo salvo las
  consultas necesarias (portada, letras, preview) y siempre desactivables.
- **Sin dependencias pesadas**: Python stdlib + archivos estáticos. `ffmpeg` solo
  para BPM.
- **Degradación limpia**: sin red, sin historial, sin `ffmpeg` o sin plugin, la
  aplicación sigue mostrando lo que tenga.
- **Código abierto**: licencia por decidir (AGPL-3.0 si integramos AMLL/Essentia).

## Fases

### P0 — Cimientos (en curso)

- [x] Portadas que cambian de canción (bug de `showCover`).
- [x] Karaoke por palabra y por línea; desfase; origen de la letra.
- [x] BPM y energía desde preview público, con caché.
- [x] Token local para la API y para el plugin.
- [x] Descargas salientes sin redirecciones y con IP validada (anti-SSRF).
- [x] `GET /api/health`, `GET /api/version`.
- [x] Configuración en servidor (`GET/PUT /api/config`) y desfase por canción.
- [x] Reloj suavizado con corrección de deriva para el karaoke.
- [x] Validar la semántica real de `listens.jsonl` (pausas, medianoche, episodios).
- [x] Empaquetado: instalador, servicio de usuario, kiosco, inhibir suspensión.

### P1 — Datos de Spotatui

- [x] `stats.py`: índice SQLite incremental del historial.
- [x] `GET /api/stats?period=7d|30d|month|year|all`.
- [x] Modo **Estadísticas**: tiempo escuchado, top pistas/artistas/álbumes,
  horas del día, rachas, tasa de salto, descubrimientos.
- [x] Recap anual estilo Wrapped con vista en la app.
- [x] Exportación del recap a HTML/JSON descargable.
- [x] Logros y pantalla de espera.
- [x] “En este día” y comparación con años anteriores.

### P1.5 — Descubrimiento y estadísticas ampliadas

- [x] Contextos escuchados (álbumes/playlists), fuentes y tasa de escucha completa.
- [x] Recomendaciones locales: redescubre, joyas ocultas, artistas nuevos y afinidades.
- [x] Modo **Descubrir** con esos bloques.
- [x] Nombres reales de playlists en los contextos (el plugin los envía).
- [x] Ranking de listas: nombre, tiempo y última escucha en la UI.
- [x] Estadísticas por artista: primera/última escucha, álbum más oído, saltos.
- [x] Mapa de gustos visual (co-ocurrencia de artistas).
- [x] Artistas relacionados (Deezer; el plugin aún no expone los de Spotify).
- [x] Carátulas en estadísticas: playlists del plugin, iTunes y respaldo Deezer.
- [x] Fotos de artista reales (Deezer, con portada de iTunes como respaldo).
- [x] Exportar recomendaciones a JSON/HTML.
- [x] Importar el historial oficial de Spotify (ZIP/JSON) con vista previa y deduplicación.
- [x] Explicar cada recomendación de Descubrir con una razón visible.
- [x] Caché en disco de traducciones y preservación de cabeceras de sección.
- [x] Mapa musical interactivo con artistas, álbumes, pistas y contextos.
- [x] Recomendaciones dentro del mapa: pistas redescubiertas, joyas ocultas y artistas relacionados.
- [x] Tipografía configurable y escalado automático por pantalla.
- [x] Calendario anual de escuchas en Estadísticas.

### P1.6 — Reproductor

- [x] Cola y disco actual enviados por el plugin (`POST /api/player`).
- [x] Controles anterior, reproducir/pausar, siguiente, posición y volumen.
- [x] Aleatorio y repetir (desactivado, cola o pista).
- [x] Letra en el reproductor, debajo del disco y del volumen, con línea actual resaltada.
- [x] Elegir una pista de la cola o del disco con `play_uri` sin cambiar de dispositivo.
- [x] Pestañas Disco actual / Cola y dispositivo activo visible.
- [x] Desplegable **Reproducir en** para transferir la reproducción a otro dispositivo Connect.
- [x] Lista de dispositivos enviada por el plugin con `get_devices`.
- [ ] Lista completa del disco aunque no esté guardado (búsqueda por álbum en Spotatui).
- [ ] Reordenar la cola o quitar pistas (la API del plugin aún no lo expone).
- [ ] Búsqueda dentro del álbum y salto por número de pista.

### P2 — Letras y tempo

- [x] Fuentes múltiples: LRCLIB, NetEase, Genius y Lyrics.ovh con caché.
- [x] Elección de fuente en Ajustes y panel desplazable para letras sin tiempos.
- [x] Interruptor para desactivar las consultas externas de letra.
- [x] Elección entre varias coincidencias con `matches` y botón Coincidencia n/N.
- [x] Traducción de letra bajo demanda con botón y conservación de tiempos.
- [x] Pantalla bilingüe con original y traducción sincronizadas y alineadas.
- [x] Romaji/transliteración de japonés y otros alfabetos.
- [x] Modo **Flow**: letra grande, traducción pequeña y vídeo de YouTube silenciado de fondo.
- [ ] Fase de beat y pulso alineado, no solo tempo.
- [ ] Precisión de BPM medida sobre un set con tempo conocido.

### P3 — Visual

- [ ] Paleta con roles y contraste APCA.
- [ ] Transiciones OKLCH y fondo mesh.
- [x] Flow con vídeo/portada desenfocada y tipografía adaptable.
- [x] Minimalista como disco girando y fondo psicodélico en flujo.
- [ ] Modo shader experimental (Shadertoy / GLava) con presupuesto de rendimiento.
- [ ] Butterchurn opcional con analizador sintético.

### P4 — Ecosistema

- [ ] Esquema de presets, sandbox y paquetes comunitarios.
- [x] CI: unittest, ruff, node --check, shellcheck y Lua (workflow añadido).
- [x] Documentación de arquitectura, protocolo y privacidad.

## Criterios de aceptación

- Un fallo de red no deja la pantalla en blanco.
- Ninguna petición sale del equipo sin una opción para desactivarla.
- El karaoke no se desvía más de 150 ms en una canción de 4 min.
- La UI mantiene 60 fps en 1280×800 y es usable en 800×480.
- Reiniciar Spotatui no requiere reiniciar el visualizer.
