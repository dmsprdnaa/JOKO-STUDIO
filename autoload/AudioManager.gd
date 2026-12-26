extends Node
## Centralized AudioManager autoload: SFX player pool with anti-spam pitch variation & Ambience crossfader.

const SFX_POOL_SIZE: int = 14
const AMBIENCE_TARGET_DB: float = -6.5
const SILENT_DB: float = -46.0

const SFX_PATHS: Dictionary = {
	&"shot": "res://assets/audio/sfx/sfx_shot.wav",
	&"empty_click": "res://assets/audio/sfx/sfx_empty_click.wav",
	&"reload_start": "res://assets/audio/sfx/sfx_reload_start.wav",
	&"reload_done": "res://assets/audio/sfx/sfx_reload_done.wav",
	&"shell_ting": "res://assets/audio/sfx/sfx_shell_ting.wav",
	&"footstep": "res://assets/audio/sfx/sfx_footstep.wav",
	&"dodge": "res://assets/audio/sfx/sfx_dodge.wav",
	&"flashlight": "res://assets/audio/sfx/sfx_flashlight.wav",
	&"player_hurt": "res://assets/audio/sfx/sfx_player_hurt.wav",
	&"enemy_hit": "res://assets/audio/sfx/sfx_enemy_hit.wav",
	&"enemy_die": "res://assets/audio/sfx/sfx_enemy_die.wav",
	&"enemy_growl": "res://assets/audio/sfx/sfx_enemy_growl.wav",
	&"pickup_ammo": "res://assets/audio/sfx/sfx_pickup_ammo.wav",
	&"pickup_medkit": "res://assets/audio/sfx/sfx_pickup_medkit.wav",
	&"wave_horn": "res://assets/audio/sfx/sfx_wave_horn.wav",
	&"victory": "res://assets/audio/sfx/sfx_victory.wav",
	&"game_over": "res://assets/audio/sfx/sfx_game_over.wav",
}

const SFX_COOLDOWN_MS: Dictionary = {
	&"shot": 45,
	&"empty_click": 110,
	&"shell_ting": 45,
	&"footstep": 140,
	&"enemy_hit": 35,
	&"enemy_die": 55,
	&"enemy_growl": 260,
	&"player_hurt": 120,
}

const AMBIENCE_PATHS: Dictionary = {
	0: "res://assets/audio/ambience/amb_sore_cerah.wav",
	1: "res://assets/audio/ambience/amb_berkabut.wav",
	2: "res://assets/audio/ambience/amb_malam.wav",
}

var _sfx_players: Array[AudioStreamPlayer] = []
var _sfx_cursor: int = 0
var _streams: Dictionary = {}
var _amb_streams: Dictionary = {}
var _last_played_ms: Dictionary = {}

var _amb_a: AudioStreamPlayer
var _amb_b: AudioStreamPlayer
var _active_amb_is_a: bool = true
var _current_amb_preset: int = -1
var _amb_tween: Tween


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_preload_audio()
	_build_players()


func _exit_tree() -> void:
	stop_all()
	_streams.clear()
	_amb_streams.clear()


func stop_all() -> void:
	if _amb_tween and _amb_tween.is_valid():
		_amb_tween.kill()
	for p in _sfx_players:
		if is_instance_valid(p):
			p.stop()
			p.stream = null
	for ap in [_amb_a, _amb_b]:
		if is_instance_valid(ap):
			ap.stop()
			ap.stream = null
	_current_amb_preset = -1


func _preload_audio() -> void:
	for id: StringName in SFX_PATHS:
		var st := _load_audio_with_ogg_fallback(SFX_PATHS[id])
		if st != null:
			_streams[id] = st
	for preset: int in AMBIENCE_PATHS:
		var st := _load_audio_with_ogg_fallback(AMBIENCE_PATHS[preset])
		if st != null:
			if st is AudioStreamWAV and st.loop_mode == AudioStreamWAV.LOOP_DISABLED:
				st.loop_mode = AudioStreamWAV.LOOP_FORWARD
				st.loop_end = int(st.get_length() * float(st.mix_rate))
			elif st is AudioStreamOggVorbis:
				st.loop = true
			_amb_streams[preset] = st


func _load_audio_with_ogg_fallback(wav_path: String) -> AudioStream:
	if ResourceLoader.exists(wav_path):
		return load(wav_path) as AudioStream
	var ogg_path := wav_path.get_basename() + ".ogg"
	if ResourceLoader.exists(ogg_path):
		return load(ogg_path) as AudioStream
	return null


func _build_players() -> void:
	var sfx_bus := &"SFX" if AudioServer.get_bus_index(&"SFX") >= 0 else &"Master"
	var amb_bus := &"Ambience" if AudioServer.get_bus_index(&"Ambience") >= 0 else &"Master"

	for i in range(SFX_POOL_SIZE):
		var p := AudioStreamPlayer.new()
		p.bus = sfx_bus
		p.max_polyphony = 1
		add_child(p)
		_sfx_players.append(p)

	_amb_a = AudioStreamPlayer.new()
	_amb_a.bus = amb_bus
	_amb_a.volume_db = SILENT_DB
	add_child(_amb_a)

	_amb_b = AudioStreamPlayer.new()
	_amb_b.bus = amb_bus
	_amb_b.volume_db = SILENT_DB
	add_child(_amb_b)


func play_sfx(id: StringName, volume_db: float = 0.0, randomize_pitch: bool = true) -> void:
	if not _streams.has(id):
		return
	var now_ms := Time.get_ticks_msec()
	var cd_ms: int = SFX_COOLDOWN_MS.get(id, 30)
	if _last_played_ms.has(id) and (now_ms - int(_last_played_ms[id])) < cd_ms:
		return
	_last_played_ms[id] = now_ms

	var player := _pick_sfx_player()
	if player == null:
		return
	player.stop()
	player.stream = _streams[id]
	player.volume_db = volume_db
	player.pitch_scale = randf_range(0.92, 1.08) if randomize_pitch else 1.0
	player.play()


func _pick_sfx_player() -> AudioStreamPlayer:
	for p in _sfx_players:
		if not p.playing:
			return p
	var chosen := _sfx_players[_sfx_cursor % _sfx_players.size()]
	_sfx_cursor = (_sfx_cursor + 1) % _sfx_players.size()
	return chosen


func play_ambience(preset: int, fade_sec: float = 1.1) -> void:
	if preset == _current_amb_preset or not _amb_streams.has(preset):
		return
	_current_amb_preset = preset
	var next_stream: AudioStream = _amb_streams[preset]

	var incoming := _amb_b if _active_amb_is_a else _amb_a
	var outgoing := _amb_a if _active_amb_is_a else _amb_b
	_active_amb_is_a = not _active_amb_is_a

	incoming.stop()
	incoming.stream = next_stream

	if fade_sec <= 0.05:
		outgoing.stop()
		outgoing.volume_db = SILENT_DB
		incoming.volume_db = AMBIENCE_TARGET_DB
		incoming.play()
		return

	incoming.volume_db = SILENT_DB
	incoming.play()

	if _amb_tween and _amb_tween.is_valid():
		_amb_tween.kill()
	_amb_tween = create_tween()
	_amb_tween.set_parallel(true).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_amb_tween.tween_property(incoming, "volume_db", AMBIENCE_TARGET_DB, fade_sec)
	if outgoing.playing:
		_amb_tween.tween_property(outgoing, "volume_db", SILENT_DB, fade_sec)
		_amb_tween.chain().tween_callback(outgoing.stop)


func set_bus_volume_linear(bus_name: StringName, linear_val: float) -> void:
	var idx := AudioServer.get_bus_index(bus_name)
	if idx < 0:
		return
	var clamped := clampf(linear_val, 0.0, 1.0)
	AudioServer.set_bus_mute(idx, clamped <= 0.001)
	AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(clamped, 0.001)))


func get_bus_volume_linear(bus_name: StringName) -> float:
	var idx := AudioServer.get_bus_index(bus_name)
	if idx < 0 or AudioServer.is_bus_mute(idx):
		return 0.0
	return db_to_linear(AudioServer.get_bus_volume_db(idx))
