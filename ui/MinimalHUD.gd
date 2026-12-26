extends Control

signal retry_requested
signal endless_requested
signal main_menu_requested

@onready var hp_label: Label = $Panel/VBox/TopRow/HPLabel
@onready var hp_bar: ProgressBar = $Panel/VBox/TopRow/HPBar
@onready var ammo_label: Label = $Panel/VBox/TopRow/AmmoLabel
@onready var stamina_label: Label = $Panel/VBox/MidRow/StaminaLabel
@onready var stamina_bar: ProgressBar = $Panel/VBox/MidRow/StaminaBar
@onready var env_label: Label = $Panel/VBox/MidRow/EnvLabel
@onready var wave_label: Label = $Panel/VBox/WaveRow/WaveLabel
@onready var training_label: Label = $Panel/VBox/WaveRow/TrainingLabel
@onready var enemy_label: Label = $Panel/VBox/WaveRow/EnemyLabel
@onready var kills_label: Label = $Panel/VBox/WaveRow/KillsLabel
@onready var training_hint_bar: PanelContainer = $TrainingHintBar
@onready var training_hint_label: Label = $TrainingHintBar/HintLabel

@onready var panel_box: PanelContainer = $Panel
@onready var controls_label: Label = $Panel/VBox/ControlsLabel

@onready var banner_panel: PanelContainer = $WaveBanner
@onready var banner_label: Label = $WaveBanner/BannerLabel
@onready var cam_toast: Label = $CameraToast
@onready var turntable_debug_panel: PanelContainer = $TurntableDebugPanel
@onready var turntable_debug_label: Label = $TurntableDebugPanel/DebugLabel
@onready var damage_vignette: ColorRect = $DamageVignette

@onready var end_overlay: ColorRect = $EndOverlay
@onready var end_title: Label = $EndOverlay/Center/Card/VBox/TitleLabel
@onready var end_stats: Label = $EndOverlay/Center/Card/VBox/StatsLabel
@onready var retry_btn: Button = $EndOverlay/Center/Card/VBox/Buttons/RetryButton
@onready var endless_btn: Button = $EndOverlay/Center/Card/VBox/Buttons/EndlessButton
@onready var menu_btn: Button = $EndOverlay/Center/Card/VBox/Buttons/MenuButton

var _flashlight_on: bool = true
var _preset_name: String = "Sore Cerah"
var _touch_active: bool = false
var _is_critical_hp: bool = false
var _pulse_time: float = 0.0
var _pulse_intensity: float = 0.0
var _banner_tween: Tween
var _vignette_tween: Tween
var _cam_toast_tween: Tween


func _ready() -> void:
	_refresh_env_label()
	banner_panel.visible = false
	cam_toast.visible = false
	turntable_debug_panel.visible = false
	set_training_mode(false, 1.0)
	end_overlay.visible = false
	retry_btn.pressed.connect(func() -> void: retry_requested.emit())
	endless_btn.pressed.connect(func() -> void: endless_requested.emit())
	menu_btn.pressed.connect(func() -> void: main_menu_requested.emit())
	get_viewport().size_changed.connect(apply_safe_area)
	apply_safe_area()


func _process(delta: float) -> void:
	var mat := damage_vignette.material as ShaderMaterial
	if mat == null:
		return
	if _is_critical_hp and not get_tree().paused:
		_pulse_time += delta
		var target := 0.20 + (0.5 + 0.5 * sin(_pulse_time * 3.8)) * 0.22
		_pulse_intensity = lerpf(_pulse_intensity, target, clampf(delta * 8.0, 0.0, 1.0))
	else:
		_pulse_intensity = lerpf(_pulse_intensity, 0.0, clampf(delta * 6.0, 0.0, 1.0))
	mat.set_shader_parameter("pulse_intensity", _pulse_intensity)


func update_stats(
	hp: int,
	max_hp: int,
	stamina: float,
	max_stamina: float,
	ammo: int,
	mag_size: int,
	reserve: int,
	is_reloading: bool
) -> void:
	hp_label.text = "HP %d/%d" % [hp, max_hp]
	hp_bar.max_value = float(maxi(max_hp, 1))
	hp_bar.value = clampf(float(hp), 0.0, hp_bar.max_value)
	_is_critical_hp = hp > 0 and (float(hp) / float(maxi(max_hp, 1))) <= 0.30

	var stm_pct := int(round((stamina / maxf(max_stamina, 1.0)) * 100.0))
	stamina_label.text = "STM %d%%" % stm_pct
	stamina_bar.max_value = maxf(max_stamina, 1.0)
	stamina_bar.value = clampf(stamina, 0.0, stamina_bar.max_value)

	if is_reloading:
		ammo_label.text = "PELURU: RELOAD..."
		ammo_label.modulate = Color(1.0, 0.84, 0.36, 1.0)
	elif ammo <= 0 and reserve <= 0:
		ammo_label.text = "PELURU: 0 / 0"
		ammo_label.modulate = Color(1.0, 0.38, 0.38, 1.0)
	elif ammo <= 1:
		ammo_label.text = "PELURU: %d/%d (%d)" % [ammo, mag_size, reserve]
		ammo_label.modulate = Color(1.0, 0.68, 0.32, 1.0)
	else:
		ammo_label.text = "PELURU: %d/%d (%d)" % [ammo, mag_size, reserve]
		ammo_label.modulate = Color(0.92, 0.96, 0.92, 1.0)


func set_environment_status(flashlight_on: bool, preset_name: String) -> void:
	_flashlight_on = flashlight_on
	_preset_name = preset_name
	_refresh_env_label()


func set_wave_info(wave_num: int, total_waves: int, is_endless: bool) -> void:
	if is_endless:
		wave_label.text = "GELOMBANG %d (ENDLESS)" % wave_num
	else:
		wave_label.text = "GELOMBANG %d/%d" % [wave_num, total_waves]


func set_enemy_stats(remaining: int, kills: int) -> void:
	enemy_label.text = "MUSUH: %d" % remaining
	kills_label.text = "ELIMINASI: %d" % kills


func set_training_mode(active: bool, time_scale_val: float = 1.0) -> void:
	wave_label.visible = not active
	enemy_label.visible = not active
	kills_label.visible = not active
	training_label.visible = active
	training_hint_bar.visible = active
	update_training_timescale(time_scale_val)


func update_training_timescale(time_scale_val: float) -> void:
	if is_equal_approx(time_scale_val, 1.0):
		training_label.text = "MODE TRAINING"
	else:
		training_label.text = "MODE TRAINING  •  %.2fx" % time_scale_val


func update_training_tools_hint(is_16dir: bool, auto_turntable: bool, stepped_14fps: bool) -> void:
	if training_hint_label == null:
		return
	var rig_tag := "16-DIR" if is_16dir else "8-DIR"
	var turn_tag := "ON" if auto_turntable else "OFF"
	var step_tag := "14FPS" if stepped_14fps else "60FPS"
	training_hint_label.text = "Space: Loncat | Ctrl: Jongkok/Roll | R: Reload | Z: Zoom | F1: Slow | F2: Sendi | F3/L: Cuaca | F4: Putar[%s] | F5: Rig[%s] | F6: Step[%s] | F7: SpineBrute | F8: Clear | F9: Keluar" % [
		turn_tag, rig_tag, step_tag
	]


func show_banner(text: String, auto_hide_sec: float = 0.0) -> void:
	banner_label.text = text
	banner_panel.visible = true
	banner_panel.modulate.a = 1.0
	if _banner_tween and _banner_tween.is_valid():
		_banner_tween.kill()
	if auto_hide_sec > 0.0:
		_banner_tween = create_tween()
		_banner_tween.tween_interval(auto_hide_sec)
		_banner_tween.tween_property(banner_panel, "modulate:a", 0.0, 0.45)
		_banner_tween.tween_callback(func() -> void: banner_panel.visible = false)


func show_game_over(wave_num: int, total_kills: int) -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	banner_panel.visible = false
	end_title.text = "GUGUR DI HUTAN"
	end_title.modulate = Color(1.0, 0.42, 0.38, 1.0)
	end_stats.text = "Bertahan hingga Gelombang %d  |  Total Eliminasi: %d" % [wave_num, total_kills]
	endless_btn.visible = false
	end_overlay.visible = true
	retry_btn.grab_focus()


func show_victory(total_kills: int, hp_left: int, max_hp: int) -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	banner_panel.visible = false
	end_title.text = "BERTAHAN HIDUP - MENANG!"
	end_title.modulate = Color(0.55, 0.96, 0.62, 1.0)
	end_stats.text = "Semua 3 Gelombang Selesai  |  Total Eliminasi: %d  |  Sisa HP: %d/%d" % [total_kills, hp_left, max_hp]
	endless_btn.visible = true
	end_overlay.visible = true
	endless_btn.grab_focus()


func flash_damage_vignette() -> void:
	var mat := damage_vignette.material as ShaderMaterial
	if mat == null:
		return
	if _vignette_tween and _vignette_tween.is_valid():
		_vignette_tween.kill()
	mat.set_shader_parameter("flash_intensity", 1.0)
	_vignette_tween = create_tween()
	_vignette_tween.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_vignette_tween.tween_property(mat, "shader_parameter/flash_intensity", 0.0, 0.42)


func hide_end_screen() -> void:
	end_overlay.visible = false


func show_camera_toast(text: String) -> void:
	cam_toast.text = text
	cam_toast.visible = true
	cam_toast.modulate.a = 1.0
	if _cam_toast_tween and _cam_toast_tween.is_valid():
		_cam_toast_tween.kill()
	_cam_toast_tween = create_tween()
	_cam_toast_tween.tween_interval(1.4)
	_cam_toast_tween.tween_property(cam_toast, "modulate:a", 0.0, 0.4)
	_cam_toast_tween.tween_callback(func() -> void: cam_toast.visible = false)


func reset_hud() -> void:
	end_overlay.visible = false
	banner_panel.visible = false
	cam_toast.visible = false
	turntable_debug_panel.visible = false
	set_training_mode(false, 1.0)
	if _cam_toast_tween and _cam_toast_tween.is_valid():
		_cam_toast_tween.kill()
	if _banner_tween and _banner_tween.is_valid():
		_banner_tween.kill()
	if _vignette_tween and _vignette_tween.is_valid():
		_vignette_tween.kill()
	_is_critical_hp = false
	_pulse_intensity = 0.0
	_pulse_time = 0.0
	var mat := damage_vignette.material as ShaderMaterial
	if mat:
		mat.set_shader_parameter("flash_intensity", 0.0)
		mat.set_shader_parameter("pulse_intensity", 0.0)


func update_turntable_debug(show_debug: bool, rig_name: String = "16-DIR", angle_deg: float = 0.0, sector_label: String = "S", frame_idx: int = 0, flip_h: bool = false) -> void:
	if turntable_debug_panel == null or turntable_debug_label == null:
		return
	turntable_debug_panel.visible = show_debug
	if show_debug:
		turntable_debug_label.text = "RIG: %s | Sudut: %.1f° | Sektor: %s | frame_idx: %d | flip_h: %s" % [rig_name, angle_deg, sector_label, frame_idx, str(flip_h).to_lower()]


func set_touch_controls_visible(is_touch: bool) -> void:
	_touch_active = is_touch
	controls_label.visible = not is_touch
	_refresh_env_label()


func apply_safe_area() -> void:
	if DisplayServer.get_name() == "headless" or panel_box == null:
		return
	var win_size := DisplayServer.window_get_size()
	var safe := DisplayServer.get_display_safe_area()
	if win_size.x <= 0 or win_size.y <= 0 or safe.size.x <= 0 or safe.size.y <= 0:
		return
	var vp_size := get_viewport().get_visible_rect().size
	var sx := vp_size.x / float(win_size.x)
	var sy := vp_size.y / float(win_size.y)
	var pad_left := maxf(0.0, float(safe.position.x) * sx)
	var pad_top := maxf(0.0, float(safe.position.y) * sy)
	panel_box.offset_left = 10.0 + pad_left
	panel_box.offset_top = 10.0 + pad_top
	banner_panel.offset_top = 12.0 + pad_top


func _refresh_env_label() -> void:
	if env_label == null:
		return
	var f_txt := "ON" if _flashlight_on else "OFF"
	if _touch_active:
		env_label.text = "Senter: %s | %s" % [f_txt, _preset_name]
	else:
		env_label.text = "[F] Senter: %s | [L/F3] %s" % [f_txt, _preset_name]
