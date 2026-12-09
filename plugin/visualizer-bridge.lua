-- Sends Spotatui's current playback state to the local visualizer page.
-- This plugin uses only the Spotatui scripting API and loopback HTTP.
spotatui.require_api(6)

local ENDPOINT = "http://127.0.0.1:47621/api/state"
local NAMES_ENDPOINT = "http://127.0.0.1:47621/api/context-names"
local IMAGES_ENDPOINT = "http://127.0.0.1:47621/api/context-images"
local PLAYER_ENDPOINT = "http://127.0.0.1:47621/api/player"
local active_key = nil
local cover_url = nil
local lyrics = { status = "not_started", synced = false, lines = {}, source = "none" }
local last_http_error_at = 0
local publish

local function cache_dir()
  local base = os.getenv("XDG_CACHE_HOME")
  if base and base:sub(1, 1) == "/" then
    return base
  end
  return (os.getenv("HOME") or "") .. "/.cache"
end

local function read_token()
  local file = io.open(cache_dir() .. "/spotatui-visualizer/token", "r")
  if not file then
    return ""
  end
  local token = file:read("*a") or ""
  file:close()
  return (token:gsub("%s+$", ""))
end

local token = read_token()
local token_retried = false

local function current_playback()
  return spotatui.playback()
end

local function track_key(track)
  if not track then return nil end
  return track.uri or (track.name .. "\0" .. table.concat(track.artists or {}, ","))
end

local function fetch_cover(track, key)
  if track.image_url and track.image_url ~= "" then
    cover_url = track.image_url
    return
  end

  -- Spotify's playback snapshot intentionally omits an image URL. Search through
  -- Spotatui itself and take the matching result's album artwork instead.
  local spotify_id = track.id
  if not spotify_id and track.uri then
    spotify_id = track.uri:match("^spotify:track:([^:]+)")
  end
  if not spotify_id or not track.uri or not track.uri:match("^spotify:") then
    cover_url = nil
    return
  end

  local query = track.name .. " " .. table.concat(track.artists or {}, " ")
  spotatui.get_search_results(query, function(results, err)
    if err or not results or track_key((current_playback() or {}).track) ~= key then
      return
    end
    for _, candidate in ipairs(results.tracks or {}) do
      if candidate.id == spotify_id and candidate.image_url then
        cover_url = candidate.image_url
        publish()
        return
      end
    end
  end)
end

local function lrc_time(minutes, seconds, fraction)
  return (tonumber(minutes) * 60 + tonumber(seconds)) * 1000
    + tonumber("0." .. fraction) * 1000
end

-- Enhanced LRC puts a `<mm:ss.xx>` tag before each word. Returns nil when the
-- line has fewer than two tagged words, so plain lines keep their text.
local function parse_word_tags(content)
  local words = {}
  local position = 1
  local current = nil
  while true do
    local start_at, end_at, minutes, seconds, fraction =
      content:find("<(%d+):(%d+)%.(%d+)>", position)
    if not start_at then break end
    if current then
      current.text = content:sub(current.from, start_at - 1)
      words[#words + 1] = current
    end
    current = { time_ms = lrc_time(minutes, seconds, fraction), from = end_at + 1 }
    position = end_at + 1
  end
  if current then
    current.text = content:sub(current.from)
    words[#words + 1] = current
  end

  local cleaned = {}
  for _, word in ipairs(words) do
    local text = word.text:gsub("^%s+", ""):gsub("%s+$", " ")
    if text ~= "" then
      cleaned[#cleaned + 1] = { time_ms = word.time_ms, text = text }
    end
  end
  if #cleaned < 2 then
    return nil
  end
  return cleaned
end

local function parse_lrc(text)
  local out = {}
  for raw in text:gmatch("[^\r\n]+") do
    local minutes, seconds, fraction, content = raw:match("^%[(%d+):(%d+)%.(%d+)%](.*)$")
    if minutes then
      local line = {
        time_ms = lrc_time(minutes, seconds, fraction),
        text = (content or ""):gsub("<%d+:%d+%.%d+>", ""),
      }
      local words = parse_word_tags(content or "")
      if words then
        line.words = words
      end
      out[#out + 1] = line
    end
  end
  return out
end

-- Some providers return timed lines without a `synced` flag. Treat two or more
-- ordered timestamps as enough to highlight the current line.
local function lines_look_synced(lines)
  local timed = 0
  local previous = -1
  for _, line in ipairs(lines or {}) do
    local at = tonumber(line.time_ms) or 0
    if at > 0 then
      timed = timed + 1
      if at < previous then return false end
      previous = at
    end
  end
  return timed >= 2
end

local function fetch_lyrics(key)
  lyrics = { status = "loading", synced = false, lines = {}, source = "none" }
  spotatui.get_lyrics(function(result, err)
    if track_key((current_playback() or {}).track) ~= key then return end
    if not err and result and (result.status == "found" or (result.lines and #result.lines > 0)) then
      lyrics = {
        status = result.status or "found",
        synced = result.synced == true or lines_look_synced(result.lines),
        lines = result.lines or {},
        source = "spotatui",
      }
      publish()
      return
    end

    -- Spotatui did not resolve lyrics. Try LRCLIB as a free fallback.
    local pb = current_playback()
    local track = pb and pb.track or nil
    if not track then
      lyrics = { status = "not_found", synced = false, lines = {}, source = "none" }
      publish()
      return
    end

    local function url_encode(value)
      value = tostring(value or "")
      return value:gsub("([^%w%-%_%.%~])", function(char)
        return string.format("%%%02X", string.byte(char))
      end)
    end

    local url = "https://lrclib.net/api/get?artist_name="
      .. url_encode(track.artists and track.artists[1] or "")
      .. "&track_name=" .. url_encode(track.name or "")
    spotatui.http_get(url, function(response, http_err)
      if track_key((current_playback() or {}).track) ~= key then return end
      if http_err or not response or not response.ok then
        lyrics = { status = "not_found", synced = false, lines = {}, source = "none" }
        publish()
        return
      end
      local ok, data = pcall(spotatui.json_decode, response.body)
      if not ok or not data then
        lyrics = { status = "not_found", synced = false, lines = {}, source = "none" }
        publish()
        return
      end
      local lines = {}
      if data.syncedLyrics and data.syncedLyrics ~= "" then
        lines = parse_lrc(data.syncedLyrics)
      end
      if #lines == 0 and data.plainLyrics and data.plainLyrics ~= "" then
        for raw in data.plainLyrics:gmatch("[^\r\n]+") do
          lines[#lines + 1] = { time_ms = 0, text = raw }
        end
      end
      lyrics = {
        status = #lines > 0 and "found" or "not_found",
        synced = #lines > 0 and lines[1].time_ms ~= 0,
        lines = lines,
        source = #lines > 0 and "lrclib" or "none",
      }
      publish()
    end)
  end)
end

local function song_from_track(track)
  if not track then return nil end
  return {
    uri = track.uri,
    title = track.name,
    artists = track.artists or {},
    album = track.album or "",
    album_id = track.album_id,
    duration_ms = track.duration_ms or 0,
    track_number = track.track_number or 0,
    image_url = track.image_url,
    is_local = track.is_local == true,
  }
end

local function same_album(track, song)
  if not track or not song then return false end
  if track.album_id and song.album_id then
    return track.album_id == song.album_id
  end
  return track.album ~= "" and track.album == song.album
end

-- If the album is not in the saved library, reconstruct what we can from the
-- play queue: the current track plus the tracks that share its album.
local function album_from_queue(track, current, items)
  if not track or track.album == "" then return nil end
  local entries = {}
  local seen = {}
  local function add(song, order)
    if not song or not same_album(track, song) then return end
    local key = song.uri or (song.title .. "\0" .. table.concat(song.artists or {}, ","))
    if seen[key] then return end
    seen[key] = true
    entries[#entries + 1] = { song = song, order = order }
  end
  add(current, 0)
  for index, song in ipairs(items or {}) do
    add(song, index)
  end
  if #entries < 2 then return nil end
  table.sort(entries, function(a, b)
    local left = a.song.track_number or 0
    local right = b.song.track_number or 0
    if left > 0 and right > 0 and left ~= right then return left < right end
    return a.order < b.order
  end)
  local tracks = {}
  for _, entry in ipairs(entries) do tracks[#tracks + 1] = entry.song end
  return {
    id = track.album_id,
    name = track.album,
    image_url = tracks[1] and tracks[1].image_url or nil,
    total_tracks = #tracks,
    tracks = tracks,
  }
end

local function album_from_library(track, saved)
  if not track then return nil end
  for _, entry in ipairs(saved or {}) do
    local album = entry.album or entry
    local same_id = track.album_id and album.id and album.id == track.album_id
    local same_name = track.album ~= "" and album.name == track.album
    if same_id or same_name then
      local tracks = {}
      for _, item in ipairs(album.tracks or {}) do
        local song = song_from_track(item)
        if song then tracks[#tracks + 1] = song end
      end
      return {
        id = album.id,
        uri = album.uri,
        name = album.name,
        image_url = album.image_url,
        release_date = album.release_date,
        total_tracks = album.total_tracks,
        tracks = tracks,
      }
    end
  end
  return nil
end

-- Queue and current-album track list are heavier than the per-second state, so
-- they are only fetched when the web page asks for them.
publish_player = function()
  local payload = { queue = { current = nil, items = {} }, album = nil }
  local saved = {}

  local function finish()
    local pb = current_playback()
    local track = pb and pb.track or nil
    if not payload.queue.current then
      payload.queue.current = song_from_track(track)
    end
    payload.album = album_from_library(track, saved)
      or album_from_queue(
        track or payload.queue.current,
        payload.queue.current,
        payload.queue.items
      )
    local ok, body = pcall(spotatui.json_encode, payload)
    if not ok then
      spotatui.log("visualizer bridge: could not encode player data")
      return
    end
    spotatui.http_post(
      PLAYER_ENDPOINT,
      body,
      {
        ["content-type"] = "application/json",
        ["x-visualizer-token"] = token,
      },
      function(response)
        if response and response.status == 401 then
          token = read_token()
        end
      end
    )
  end

  local pending = 2
  local function done()
    pending = pending - 1
    if pending == 0 then finish() end
  end

  spotatui.get_queue(function(queue, err)
    if not err and queue then
      if queue.currently_playing and queue.currently_playing.track then
        payload.queue.current = song_from_track(queue.currently_playing.track)
      end
      for _, item in ipairs(queue.items or {}) do
        if item.kind == "track" and item.track then
          local song = song_from_track(item.track)
          if song then payload.queue.items[#payload.queue.items + 1] = song end
        end
      end
    end
    done()
  end)

  spotatui.get_saved_albums(function(albums, err)
    if not err and albums then
      saved = albums
    end
    done()
  end)

  -- Devices are fetched in parallel but never block the queue: if they arrive
  -- late, the player payload is published again with the list attached.
  spotatui.get_devices(function(devices, err)
    if not err and type(devices) == "table" then
      payload.devices = devices
      if pending == 0 then finish() end
    end
  end)
end

local function run_commands(response)
  if not response or not response.body or response.body == "" then return end
  local ok, data = pcall(spotatui.json_decode, response.body)
  if not ok or type(data) ~= "table" then return end
  for _, command in ipairs(data.commands or {}) do
    local action = command.action
    if action == "play" then
      spotatui.play()
    elseif action == "pause" then
      spotatui.pause()
    elseif action == "next" then
      spotatui.next()
    elseif action == "previous" then
      spotatui.previous()
    elseif action == "seek" then
      spotatui.seek(tonumber(command.position_ms) or 0)
    elseif action == "volume" then
      spotatui.set_volume(tonumber(command.percent) or 0)
    elseif action == "shuffle" then
      spotatui.shuffle(command.on == true)
    elseif action == "repeat" then
      spotatui.set_repeat(command.mode or "off")
    elseif action == "play_uri" then
      local played, play_err = pcall(spotatui.play_uri, command.uri)
      if not played then
        spotatui.log("visualizer bridge: play_uri failed: " .. tostring(play_err))
      end
    elseif action == "transfer" then
      local moved, move_err = pcall(spotatui.transfer_playback, command.device_id)
      if not moved then
        spotatui.log("visualizer bridge: transfer failed: " .. tostring(move_err))
      else
        spotatui.set_timeout(1200, function()
          publish_player()
        end)
      end
    elseif action == "refresh_player" then
      publish_player()
    end
  end
end

publish = function()
  local pb = current_playback()
  local track = pb and pb.track or nil
  local payload = {
    bridge_version = 1,
    track = track and {
      uri = track.uri,
      id = track.id,
      title = track.name,
      artists = track.artists or {},
      album = track.album or "",
      duration_ms = track.duration_ms or 0,
      track_number = track.track_number or 0,
      album_id = track.album_id,
      is_local = track.is_local == true,
      is_live = pb and pb.is_live == true or false,
      cover_url = cover_url,
    } or nil,
    is_playing = pb and pb.is_playing == true or false,
    progress_ms = pb and pb.progress_ms or 0,
    duration_ms = track and track.duration_ms or 0,
    volume_percent = pb and pb.volume_percent or nil,
    shuffle = pb and pb.shuffle == true or false,
    repeat_mode = pb and pb["repeat"] or "off",
    device = pb and pb.device or nil,
    lyrics = lyrics,
  }

  local ok, body = pcall(spotatui.json_encode, payload)
  if not ok then
    spotatui.log("visualizer bridge: could not encode playback state")
    return
  end
  spotatui.http_post(
    ENDPOINT,
    body,
    {
      ["content-type"] = "application/json",
      ["x-visualizer-token"] = token,
    },
    function(response, err)
      if response and response.status == 401 and not token_retried then
        token_retried = true
        token = read_token()
        publish()
        return
      end
      if err or (response and not response.ok) then
        local now = os.time()
        if now - last_http_error_at >= 60 then
          last_http_error_at = now
          spotatui.log("visualizer bridge: local page is not running")
        end
      else
        last_http_error_at = 0
        token_retried = false
        run_commands(response)
      end
    end
  )
end

-- Playlist names for the statistics/contexts screen. Sent once at start and
-- every six hours; the server caches them on disk.
local function publish_context_names()
  spotatui.get_playlists(function(playlists, err)
    if err or not playlists then
      return
    end
    local names = {}
    local images = {}
    local count = 0
    for _, playlist in ipairs(playlists) do
      if playlist.uri and playlist.name then
        names[playlist.uri] = playlist.name
        count = count + 1
        if playlist.image_url and playlist.image_url ~= "" then
          images[playlist.uri] = playlist.image_url
        end
      end
    end
    if count == 0 then
      return
    end
    local headers = {
      ["content-type"] = "application/json",
      ["x-visualizer-token"] = token,
    }
    local ok, body = pcall(spotatui.json_encode, { names = names })
    if not ok then
      return
    end
    spotatui.http_post(NAMES_ENDPOINT, body, headers, function(response)
      if response and response.status == 401 then
        token = read_token()
      end
    end)
    if next(images) then
      local images_ok, images_body = pcall(spotatui.json_encode, { images = images })
      if images_ok then
        spotatui.http_post(IMAGES_ENDPOINT, images_body, headers, function(response)
          if response and response.status == 401 then
            token = read_token()
          end
        end)
      end
    end
  end)
end

local function refresh_track()
  local pb = current_playback()
  local track = pb and pb.track or nil
  local key = track_key(track)
  if key == active_key then
    publish()
    return
  end

  active_key = key
  cover_url = nil
  lyrics = { status = "not_started", synced = false, lines = {} }
  if track then
    fetch_cover(track, key)
    fetch_lyrics(key)
  end
  publish()
end

spotatui.on("start", function()
  refresh_track()
  publish_context_names()
end)
spotatui.on("track_change", refresh_track)
spotatui.on("playback_state_change", publish)
spotatui.on("seek", publish)

-- Refresh progress and reconnect automatically when the browser starts later.
spotatui.set_interval(6 * 60 * 60 * 1000, publish_context_names)

spotatui.set_interval(1000, function()
  local pb = current_playback()
  local key = track_key(pb and pb.track or nil)
  if key ~= active_key then
    refresh_track()
  else
    publish()
  end
end)
