extends CanvasLayer
## Modular multi-touch mobile controls overlay with safe-area padding, twin-stick combat, and 360 camera orbit/pinch/quick-turn.

signal pause_pressed

@onready var root_control: Control = $RootControl
@onready var cam_drag_zone: CameraDragZone = $RootControl/CameraDragZone
@onready var left_stick: TouchStickControl = $RootControl/LeftJoystick
@onready var right_stick: TouchStickControl = $RootControl/RightJoystick
@onready var crouch_slide_btn: TouchButton = $RootControl/ActionCluster/CrouchSlideBtn
@onready var jump_btn: TouchButton = $RootControl/ActionCluster/JumpBtn
@onready var reload_btn: TouchButton = $RootControl/ActionCluster/ReloadBtn
@onready var flashlight_btn: TouchButton = $RootControl/ActionCluster/FlashlightBtn
@onready var rotate_left_btn: TouchButton = $RootControl/CameraButtons/RotateLeftBtn
@onready var rotate_right_btn: TouchButton = $RootControl/CameraButtons/RotateRightBtn
@onready var reset_cam_btn: TouchButton = $RootControl/CameraButtons/ResetCamBtn
@onready var pause_btn: TouchButton = $RootControl/PauseBtn

var _input_ctrl: InputController
var _camera_rig: CameraRig


func _ready() -> void:
	visible = false
	left_stick.stick_updated.connect(_on_left_stick_updated)
	right_stick.stick_updated.connect(_on_right_stick_updated)
	crouch_slide_btn.triggered.connect(_on_crouch_slide_pressed)
	jump_btn.triggered.connect(_on_jump_pressed)
	reload_btn.triggered.connect(_on_reload_pressed)
	flashlight_btn.triggered.connect(_on_flashlight_pressed)
	pause_btn.triggered.connect(func() -> void: pause_pressed.emit())

	rotate_left_btn.tapped.connect(func() -> void:
		if _camera_rig: _camera_rig.snap_yaw(45.0)
	)
	rotate_left_btn.held.connect(func(dt: float) -> void:
		if _camera_rig: _camera_rig.rotate_yaw(_camera_rig.yaw_speed * dt)
	)
	rotate_right_btn.tapped.connect(func() -> void:
		if _camera_rig: _camera_rig.snap_yaw(-45.0)
	)
	rotate_right_btn.held.connect(func(dt: float) -> void:
		if _camera_rig: _camera_rig.rotate_yaw(-_camera_rig.yaw_speed * dt)
	)
	reset_cam_btn.triggered.connect(func() -> void:
		if _camera_rig: _camera_rig.reset_yaw()
	)
	reset_cam_btn.visible = false

	get_viewport().size_changed.connect(_apply_safe_area)
	_apply_safe_area()


func bind_input_controller(ctrl: InputController) -> void:
	_input_ctrl = ctrl


func bind_camera_rig(rig: CameraRig) -> void:
	_camera_rig = rig
	cam_drag_zone.bind_camera_rig(rig)


func _process(_delta: float) -> void:
	if not visible or _camera_rig == null:
		return
	reset_cam_btn.visible = _camera_rig.get_yaw_offset_deg() > 12.0


func set_controls_visible(active: bool) -> void:
	visible = active
	if not active:
		reset_all_inputs()
	else:
		_apply_safe_area()


func reset_all_inputs() -> void:
	cam_drag_zone.reset_zone()
	left_stick.reset_stick()
	right_stick.reset_stick()
	crouch_slide_btn.reset_button()
	jump_btn.reset_button()
	reload_btn.reset_button()
	flashlight_btn.reset_button()
	rotate_left_btn.reset_button()
	rotate_right_btn.reset_button()
	reset_cam_btn.reset_button()
	pause_btn.reset_button()
	if _input_ctrl:
		_input_ctrl.set_virtual_move(Vector2.ZERO)
		_input_ctrl.set_virtual_aim(Vector2.ZERO, false, false)


func update_player_state(
	stamina: float,
	dodge_cost: float,
	can_dodge_cd: bool,
	ammo: int,
	mag_size: int,
	reserve: int,
	is_reloading: bool,
	flashlight_on: bool,
	ctx_action: String = "JONGKOK",
	can_jump: bool = true
) -> void:
	if ctx_action == "ROLL" or ctx_action == "SLIDE":
		crouch_slide_btn.set_contextual_display("ROLL", TouchButton.IconType.DODGE)
		crouch_slide_btn.set_visual_state(stamina >= dodge_cost and can_dodge_cd, true, false)
	elif ctx_action == "BERDIRI":
		crouch_slide_btn.set_contextual_display("BERDIRI", TouchButton.IconType.CROUCH)
		crouch_slide_btn.set_visual_state(true, false, true)
	else:
		crouch_slide_btn.set_contextual_display("JONGKOK", TouchButton.IconType.CROUCH)
		crouch_slide_btn.set_visual_state(true, false, false)
	jump_btn.set_visual_state(can_jump, false, false)
	var needs_reload := ammo == 0 and reserve > 0 and not is_reloading
	var can_reload := not is_reloading and ammo < mag_size and reserve > 0
	reload_btn.set_visual_state(can_reload, needs_reload, false)
	flashlight_btn.set_visual_state(true, false, flashlight_on)


func _on_left_stick_updated(out: Vector2, _is_active: bool, _in_fire: bool) -> void:
	if _input_ctrl:
		_input_ctrl.set_virtual_move(out)


func _on_right_stick_updated(out: Vector2, is_active: bool, in_fire: bool) -> void:
	if _input_ctrl:
		_input_ctrl.set_virtual_aim(out, is_active, in_fire)


func _on_crouch_slide_pressed() -> void:
	if _input_ctrl:
		_input_ctrl.trigger_crouch_or_roll()


func _on_jump_pressed() -> void:
	if _input_ctrl:
		_input_ctrl.trigger_jump()


func _on_reload_pressed() -> void:
	if _input_ctrl:
		_input_ctrl.trigger_reload()


func _on_flashlight_pressed() -> void:
	if _input_ctrl:
		_input_ctrl.trigger_flashlight_toggle()


func _apply_safe_area() -> void:
	if DisplayServer.get_name() == "headless" or root_control == null:
		return
	var win_size := DisplayServer.window_get_size()
	var safe := DisplayServer.get_display_safe_area()
	if win_size.x <= 0 or win_size.y <= 0 or safe.size.x <= 0 or safe.size.y <= 0:
		return
	var vp_size := get_viewport().get_visible_rect().size
	var scale_x := vp_size.x / float(win_size.x)
	var scale_y := vp_size.y / float(win_size.y)
	root_control.offset_left = maxf(0.0, float(safe.position.x) * scale_x)
	root_control.offset_top = maxf(0.0, float(safe.position.y) * scale_y)
	root_control.offset_right = -maxf(0.0, float(win_size.x - (safe.position.x + safe.size.x)) * scale_x)
	root_control.offset_bottom = -maxf(0.0, float(win_size.y - (safe.position.y + safe.size.y)) * scale_y)
