class_name InputController
extends Node
## Unified input abstraction supporting Desktop (WASD + Mouse Raycast) and Mobile (Twin-Stick Touch).

enum AimMode { MOUSE_RAYCAST, DIRECTION_VECTOR }

signal dodge_triggered
signal jump_triggered
signal crouch_slide_triggered
signal crouch_released
signal reload_triggered
signal flashlight_toggled_input
signal fire_triggered

var move_vector: Vector2 = Vector2.ZERO
var aim_mode: int = AimMode.MOUSE_RAYCAST
var aim_vector: Vector2 = Vector2.ZERO
var is_firing: bool = false
var is_sprinting: bool = false
var touch_controls_active: bool = false

var _virtual_move: Vector2 = Vector2.ZERO
var _virtual_aim: Vector2 = Vector2.ZERO
var _virtual_aim_active: bool = false
var _virtual_firing: bool = false


func reset_inputs() -> void:
	move_vector = Vector2.ZERO
	aim_vector = Vector2.ZERO
	_virtual_move = Vector2.ZERO
	_virtual_aim = Vector2.ZERO
	_virtual_aim_active = false
	_virtual_firing = false
	is_firing = false
	is_sprinting = false
	aim_mode = AimMode.DIRECTION_VECTOR if touch_controls_active else AimMode.MOUSE_RAYCAST


func set_touch_controls_active(active: bool) -> void:
	touch_controls_active = active
	if not active:
		_virtual_move = Vector2.ZERO
		_virtual_aim = Vector2.ZERO
		_virtual_aim_active = false
		_virtual_firing = false
		aim_mode = AimMode.MOUSE_RAYCAST
		is_firing = false


func set_virtual_move(vec: Vector2) -> void:
	_virtual_move = vec.limit_length(1.0)


func set_virtual_aim(vec: Vector2, is_active: bool, firing: bool) -> void:
	_virtual_aim_active = is_active
	_virtual_firing = firing
	if is_active and vec.length_squared() > 0.01:
		_virtual_aim = vec.normalized()
		aim_mode = AimMode.DIRECTION_VECTOR


func trigger_dodge() -> void:
	dodge_triggered.emit()


func trigger_jump() -> void:
	jump_triggered.emit()


func trigger_crouch_or_roll() -> void:
	crouch_slide_triggered.emit()


func trigger_crouch_or_slide() -> void:
	crouch_slide_triggered.emit()


func trigger_crouch_released() -> void:
	crouch_released.emit()


func trigger_reload() -> void:
	reload_triggered.emit()


func trigger_flashlight_toggle() -> void:
	flashlight_toggled_input.emit()


func is_manual_aim_active() -> bool:
	return _virtual_aim_active or _virtual_firing


func update_inputs() -> void:
	var kb_move := Input.get_vector("move_left", "move_right", "move_up", "move_down")
	if _virtual_move.length_squared() > 0.01:
		move_vector = _virtual_move.limit_length(1.0)
	else:
		move_vector = kb_move.limit_length(1.0)

	if _virtual_aim_active:
		aim_mode = AimMode.DIRECTION_VECTOR
		aim_vector = _virtual_aim
	else:
		aim_vector = _virtual_aim

	is_firing = _virtual_firing
	is_sprinting = Input.is_action_pressed("sprint") or (touch_controls_active and _virtual_move.length() >= 0.56)


func handle_unhandled_input(event: InputEvent) -> void:
	# Ignore OS/Godot-emulated mouse events synthesized from touch screens (device == -1)
	if (event is InputEventMouseButton or event is InputEventMouseMotion) and event.device == -1:
		return

	if event is InputEventMouseMotion and not _virtual_aim_active:
		if not touch_controls_active or event.relative.length_squared() > 4.0:
			aim_mode = AimMode.MOUSE_RAYCAST

	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_F:
			flashlight_toggled_input.emit()
			return

	if event.is_action_pressed("jump"):
		jump_triggered.emit()
	elif event.is_action_pressed("crouch"):
		crouch_slide_triggered.emit()
	elif event.is_action_released("crouch"):
		crouch_released.emit()
	elif event.is_action_pressed("dodge"):
		dodge_triggered.emit()
	elif event.is_action_pressed("reload"):
		reload_triggered.emit()
	elif event.is_action_pressed("fire"):
		if event is InputEventMouseButton and not _virtual_aim_active:
			aim_mode = AimMode.MOUSE_RAYCAST
		fire_triggered.emit()
