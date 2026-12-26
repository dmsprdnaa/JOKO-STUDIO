extends Node
## Manages Audio, Display, and Touch Controls settings with ConfigFile persistence at user://settings.cfg.

enum TouchControlMode { AUTO = 0, ALWAYS_ON = 1, OFF = 2 }

signal touch_mode_changed(touch_active: bool)

const SETTINGS_PATH: String = "user://settings.cfg"

var master_volume: float = 1.0
var sfx_volume: float = 1.0
var ambience_volume: float = 1.0
var fullscreen: bool = false
var touch_control_mode: int = TouchControlMode.AUTO
var _auto_touch_active: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_auto_touch_active = OS.has_feature("mobile")
	load_settings()
	apply_all()


func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) != OK:
		return
	master_volume = clampf(float(cfg.get_value("audio", "master", 1.0)), 0.0, 1.0)
	sfx_volume = clampf(float(cfg.get_value("audio", "sfx", 1.0)), 0.0, 1.0)
	ambience_volume = clampf(float(cfg.get_value("audio", "ambience", 1.0)), 0.0, 1.0)
	fullscreen = bool(cfg.get_value("display", "fullscreen", false))
	touch_control_mode = clampi(int(cfg.get_value("controls", "touch_mode", TouchControlMode.AUTO)), 0, 2)


func save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("audio", "master", master_volume)
	cfg.set_value("audio", "sfx", sfx_volume)
	cfg.set_value("audio", "ambience", ambience_volume)
	cfg.set_value("display", "fullscreen", fullscreen)
	cfg.set_value("controls", "touch_mode", touch_control_mode)
	cfg.save(SETTINGS_PATH)


func apply_all() -> void:
	apply_audio()
	apply_display()
	touch_mode_changed.emit(is_touch_controls_enabled())


func apply_audio() -> void:
	AudioManager.set_bus_volume_linear(&"Master", master_volume)
	AudioManager.set_bus_volume_linear(&"SFX", sfx_volume)
	AudioManager.set_bus_volume_linear(&"Ambience", ambience_volume)


func apply_display() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var target_mode := DisplayServer.WINDOW_MODE_FULLSCREEN if fullscreen else DisplayServer.WINDOW_MODE_WINDOWED
	if DisplayServer.window_get_mode() != target_mode:
		DisplayServer.window_set_mode(target_mode)


func is_touch_controls_enabled() -> bool:
	if touch_control_mode == TouchControlMode.ALWAYS_ON:
		return true
	if touch_control_mode == TouchControlMode.OFF:
		return false
	return _auto_touch_active


func notify_input_event(event: InputEvent) -> void:
	if touch_control_mode != TouchControlMode.AUTO:
		return
	var next_active := _auto_touch_active
	if event is InputEventScreenTouch or event is InputEventScreenDrag:
		next_active = true
	elif event is InputEventKey:
		var kev := event as InputEventKey
		if kev.pressed and not kev.echo and kev.keycode < KEY_F1:
			next_active = false
	elif not ProjectSettings.get_setting("input_devices/pointing/emulate_touch_from_mouse", false):
		if (event is InputEventMouseButton or event is InputEventMouseMotion) and event.device != -1:
			if event is InputEventMouseButton and (event as InputEventMouseButton).pressed:
				next_active = false
			elif event is InputEventMouseMotion and (event as InputEventMouseMotion).relative.length_squared() > 16.0:
				next_active = false
	if next_active != _auto_touch_active:
		_auto_touch_active = next_active
		touch_mode_changed.emit(is_touch_controls_enabled())


func set_master_volume(val: float) -> void:
	master_volume = clampf(val, 0.0, 1.0)
	AudioManager.set_bus_volume_linear(&"Master", master_volume)
	save_settings()


func set_sfx_volume(val: float) -> void:
	sfx_volume = clampf(val, 0.0, 1.0)
	AudioManager.set_bus_volume_linear(&"SFX", sfx_volume)
	save_settings()


func set_ambience_volume(val: float) -> void:
	ambience_volume = clampf(val, 0.0, 1.0)
	AudioManager.set_bus_volume_linear(&"Ambience", ambience_volume)
	save_settings()


func set_fullscreen(enabled: bool) -> void:
	fullscreen = enabled
	apply_display()
	save_settings()


func set_touch_control_mode(mode: int) -> void:
	touch_control_mode = clampi(mode, 0, 2)
	save_settings()
	touch_mode_changed.emit(is_touch_controls_enabled())
