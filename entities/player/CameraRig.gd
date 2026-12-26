class_name CameraRig
extends Node3D
## Independent 360-degree orbit camera rig with SpringArm3D, Q/E + RMB orbit, scroll zoom, and presets.

signal preset_changed(preset_name: String)

enum CameraPreset { ETHRA_COMBAT = 0, ETHRA_CINEMATIC = 1, TACTICAL = 2 }

const CAMERA_PRESETS: Array[Dictionary] = [
	{"name": "EthrA Third-Person", "length": 6.3, "pitch": -20.5, "look_y": 1.05, "fov": 45.0},
	{"name": "EthrA Sinematik", "length": 5.4, "pitch": -18.0, "look_y": 1.12, "fov": 47.0},
	{"name": "Taktis", "length": 7.8, "pitch": -24.0, "look_y": 0.92, "fov": 43.0},
]

const TRAINING_MIN_ZOOM: float = 2.4

@export var yaw_speed: float = 2.1
@export var mouse_orbit_sensitivity: float = 0.0055
@export var min_pitch_deg: float = -36.0
@export var max_pitch_deg: float = -14.0
@export var min_spring_length: float = 3.8
@export var min_zoom: float = 4.5
@export var max_zoom: float = 9.5
@export var follow_smoothing: float = 6.2
@export var mouse_look_ahead: float = 0.85
@export var velocity_lead_amount: float = 0.65
@export var velocity_lead_smoothing: float = 5.0
@export var dodge_fov_kick: float = 6.2
@export var enable_subtle_dof: bool = true

var orbit_enabled: bool = false

var _target_node: Node3D
var _preset_idx: int = CameraPreset.ETHRA_COMBAT
var _yaw: float = 0.0
var _target_yaw: float = 0.0
var _pitch_deg: float = -20.5
var _target_pitch_deg: float = -20.5
var _zoom_len: float = 6.3
var _target_zoom: float = 6.3
var _look_y: float = 1.05
var _target_look_y: float = 1.05
var _fov: float = 45.0
var _target_fov: float = 45.0
var _look_ahead_vec: Vector3 = Vector3.ZERO
var _aim_dir_xz: Vector2 = Vector2.UP
var _vel_xz: Vector3 = Vector3.ZERO
var _fov_kick: float = 0.0
var _dodge_fov_target: float = 0.0
var _dodge_dip_y: float = 0.0
var _dodge_dip_target: float = 0.0
var _dodge_roll_deg: float = 0.0
var _dodge_roll_target: float = 0.0
var _trauma: float = 0.0
var _rmb_dragging: bool = false
var _training_zoom_enabled: bool = false
var _snap_tween: Tween

@onready var spring_arm: SpringArm3D = $SpringArm3D
@onready var camera: Camera3D = $SpringArm3D/Camera3D


func _ready() -> void:
	top_level = true
	spring_arm.collision_mask = 0
	spring_arm.spring_length = maxf(_zoom_len, min_spring_length)
	spring_arm.rotation_degrees.x = _pitch_deg
	camera.fov = _fov
	_setup_dof()


func setup(target: Node3D, exclude_rid: RID) -> void:
	_target_node = target
	spring_arm.collision_mask = 0
	if exclude_rid.is_valid():
		spring_arm.add_excluded_object(exclude_rid)
	snap_to_target()


func set_orbit_enabled(enabled: bool) -> void:
	orbit_enabled = enabled
	if not enabled:
		_rmb_dragging = false


func set_aim_hint(aim_xz: Vector2) -> void:
	_aim_dir_xz = aim_xz


func set_motion_hint(aim_xz: Vector2, vel_world: Vector3) -> void:
	_aim_dir_xz = aim_xz
	_vel_xz = Vector3(vel_world.x, 0.0, vel_world.z)


func add_fov_kick(amount_deg: float) -> void:
	_fov_kick = clampf(maxf(_fov_kick, amount_deg), -6.0, 9.0)


func set_dodge_camera_effect(fov_boost_deg: float, dip_y: float, roll_deg: float) -> void:
	_dodge_fov_target = clampf(fov_boost_deg, -4.0, 8.5)
	_dodge_dip_target = clampf(dip_y, -0.35, 0.15)
	_dodge_roll_target = clampf(roll_deg, -6.0, 6.0)


func add_trauma(amount: float) -> void:
	_trauma = clampf(_trauma + amount, 0.0, 1.0)


func rotate_yaw(delta_rad: float) -> void:
	if _snap_tween and _snap_tween.is_valid():
		_snap_tween.kill()
	_target_yaw = wrapf(_target_yaw + delta_rad, -PI, PI)


func adjust_pitch(delta_deg: float) -> void:
	_target_pitch_deg = clampf(_target_pitch_deg + delta_deg, min_pitch_deg, max_pitch_deg)


func adjust_zoom(delta_len: float) -> void:
	var eff_min := TRAINING_MIN_ZOOM if _training_zoom_enabled else min_zoom
	_target_zoom = clampf(_target_zoom + delta_len, eff_min, max_zoom)


func set_training_zoom_enabled(enabled: bool) -> void:
	_training_zoom_enabled = enabled
	var eff_min := TRAINING_MIN_ZOOM if enabled else min_zoom
	_target_zoom = clampf(_target_zoom, eff_min, max_zoom)
	if not enabled:
		_zoom_len = clampf(_zoom_len, min_zoom, max_zoom)


func toggle_training_close_zoom() -> bool:
	var preset_zoom := float(CAMERA_PRESETS[_preset_idx]["length"])
	var is_close := _target_zoom < 3.9
	if is_close:
		_target_zoom = clampf(preset_zoom, min_zoom, max_zoom)
		return false
	_target_zoom = 3.1
	return true


func snap_yaw(step_deg: float) -> void:
	if _snap_tween and _snap_tween.is_valid():
		_snap_tween.kill()
	var end_yaw := _target_yaw + deg_to_rad(step_deg)
	_snap_tween = create_tween()
	_snap_tween.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_snap_tween.tween_property(self, "_target_yaw", end_yaw, 0.18)
	_snap_tween.tween_callback(func() -> void: _target_yaw = wrapf(_target_yaw, -PI, PI))


func reset_yaw() -> void:
	if _snap_tween and _snap_tween.is_valid():
		_snap_tween.kill()
	var diff := angle_difference(_target_yaw, 0.0)
	_snap_tween = create_tween()
	_snap_tween.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_snap_tween.tween_property(self, "_target_yaw", _target_yaw + diff, 0.22)
	_snap_tween.tween_callback(func() -> void: _target_yaw = 0.0)


func get_yaw_offset_deg() -> float:
	return absf(rad_to_deg(wrapf(_yaw, -PI, PI)))


func reset_orientation() -> void:
	if _snap_tween and _snap_tween.is_valid():
		_snap_tween.kill()
	_yaw = 0.0
	_target_yaw = 0.0
	_rmb_dragging = false
	_look_ahead_vec = Vector3.ZERO
	_vel_xz = Vector3.ZERO
	_fov_kick = 0.0
	_dodge_fov_target = 0.0
	_dodge_dip_y = 0.0
	_dodge_dip_target = 0.0
	_dodge_roll_deg = 0.0
	_dodge_roll_target = 0.0
	_trauma = 0.0
	apply_preset(_preset_idx, true)
	snap_to_target()


func snap_to_target() -> void:
	if _target_node == null:
		return
	var effective_len := maxf(_zoom_len, min_spring_length)
	global_position = _target_node.global_position + Vector3(0.0, _look_y, 0.0)
	rotation.y = _yaw
	spring_arm.rotation_degrees.x = _pitch_deg
	spring_arm.spring_length = effective_len
	camera.fov = _fov
	camera.position = Vector3(0.0, 0.0, effective_len)
	camera.h_offset = 0.0
	camera.v_offset = 0.0
	camera.rotation_degrees.z = 0.0


func cycle_preset() -> String:
	var next_idx := (_preset_idx + 1) % CAMERA_PRESETS.size()
	apply_preset(next_idx, false)
	return str(CAMERA_PRESETS[next_idx]["name"])


func apply_preset(idx: int, instant: bool = false) -> void:
	_preset_idx = clampi(idx, 0, CAMERA_PRESETS.size() - 1)
	var cfg: Dictionary = CAMERA_PRESETS[_preset_idx]
	_target_zoom = clampf(float(cfg["length"]), min_zoom, max_zoom)
	_target_pitch_deg = clampf(float(cfg["pitch"]), min_pitch_deg, max_pitch_deg)
	_target_look_y = float(cfg["look_y"])
	_target_fov = float(cfg["fov"])
	if instant:
		_zoom_len = _target_zoom
		_pitch_deg = _target_pitch_deg
		_look_y = _target_look_y
		_fov = _target_fov
		spring_arm.spring_length = _zoom_len
		spring_arm.rotation_degrees.x = _pitch_deg
		camera.fov = _fov
	preset_changed.emit(str(cfg["name"]))


func get_horizontal_forward() -> Vector3:
	var b := camera.global_transform.basis
	var fwd := Vector3(-b.z.x, 0.0, -b.z.z)
	return fwd.normalized() if fwd.length_squared() > 0.0001 else Vector3.FORWARD


func get_horizontal_right() -> Vector3:
	var b := camera.global_transform.basis
	var r := Vector3(b.x.x, 0.0, b.x.z)
	return r.normalized() if r.length_squared() > 0.0001 else Vector3.RIGHT


func _setup_dof() -> void:
	if not enable_subtle_dof or OS.has_feature("mobile"):
		camera.attributes = null
		return
	var method: String = str(ProjectSettings.get_setting("rendering/renderer/rendering_method", "forward_plus"))
	if method == "gl_compatibility":
		camera.attributes = null
		return
	var attrs := CameraAttributesPractical.new()
	attrs.dof_blur_far_enabled = true
	attrs.dof_blur_far_distance = 18.5
	attrs.dof_blur_far_transition = 10.0
	attrs.dof_blur_near_enabled = true
	attrs.dof_blur_near_distance = 2.4
	attrs.dof_blur_near_transition = 1.4
	attrs.dof_blur_amount = 0.05
	camera.attributes = attrs


func _unhandled_input(event: InputEvent) -> void:
	if not orbit_enabled:
		_rmb_dragging = false
		return

	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.device == -1:
			return
		if mb.button_index == MOUSE_BUTTON_RIGHT or mb.button_index == MOUSE_BUTTON_MIDDLE:
			_rmb_dragging = mb.pressed
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			adjust_zoom(-0.65)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			adjust_zoom(0.65)

	elif event is InputEventMouseMotion and _rmb_dragging:
		var mm := event as InputEventMouseMotion
		if mm.device != -1:
			_target_yaw = wrapf(_target_yaw - mm.relative.x * mouse_orbit_sensitivity, -PI, PI)
			_target_pitch_deg = clampf(
				_target_pitch_deg - mm.relative.y * mouse_orbit_sensitivity * 22.0,
				min_pitch_deg,
				max_pitch_deg
			)


func _process(delta: float) -> void:
	if not orbit_enabled or _target_node == null:
		return

	var q_down := Input.is_key_pressed(KEY_Q)
	var e_down := Input.is_key_pressed(KEY_E)
	if q_down and not e_down:
		rotate_yaw(yaw_speed * delta)
	elif e_down and not q_down:
		rotate_yaw(-yaw_speed * delta)

	var t := clampf(delta * 10.0, 0.0, 1.0)
	_yaw = lerp_angle(_yaw, _target_yaw, clampf(delta * 12.0, 0.0, 1.0))
	_pitch_deg = lerpf(_pitch_deg, _target_pitch_deg, t)
	_zoom_len = lerpf(_zoom_len, _target_zoom, t)
	_look_y = lerpf(_look_y, _target_look_y, clampf(delta * 6.0, 0.0, 1.0))
	_fov = lerpf(_fov, _target_fov, clampf(delta * 6.0, 0.0, 1.0))
	if absf(_dodge_fov_target) > 0.01:
		_fov_kick = lerpf(_fov_kick, _dodge_fov_target, clampf(delta * 16.0, 0.0, 1.0))
	else:
		_fov_kick = lerpf(_fov_kick, 0.0, clampf(delta * 7.5, 0.0, 1.0))
	_dodge_dip_y = lerpf(_dodge_dip_y, _dodge_dip_target, clampf(delta * 14.0, 0.0, 1.0))
	_dodge_roll_deg = lerpf(_dodge_roll_deg, _dodge_roll_target, clampf(delta * 14.0, 0.0, 1.0))

	var cam_fwd := get_horizontal_forward()
	var is_dodging := absf(_dodge_fov_target) > 0.05 or absf(_dodge_dip_target) > 0.01
	var toward_cam := 0.0
	if is_dodging and _vel_xz.length_squared() > 0.25:
		toward_cam = clampf(-_vel_xz.normalized().dot(cam_fwd), 0.0, 1.0)

	var vel_lead := _vel_xz.limit_length(6.5) / 6.5 * velocity_lead_amount
	if toward_cam > 0.05:
		vel_lead *= lerpf(1.0, 0.35, toward_cam)
	var aim_lead := Vector3(_aim_dir_xz.x, 0.0, _aim_dir_xz.y) * (mouse_look_ahead * 0.45)
	var desired_ahead := vel_lead + aim_lead
	_look_ahead_vec = _look_ahead_vec.lerp(desired_ahead, clampf(delta * velocity_lead_smoothing, 0.0, 1.0))

	var eff_dip_y := _dodge_dip_y * lerpf(1.0, 0.30, toward_cam)
	var target_pivot := _target_node.global_position + Vector3(0.0, _look_y + eff_dip_y, 0.0) + _look_ahead_vec
	var safe_len := maxf(_zoom_len, TRAINING_MIN_ZOOM if _training_zoom_enabled else min_spring_length)
	var eff_follow := follow_smoothing
	if is_dodging:
		eff_follow = lerpf(follow_smoothing, 16.5, maxf(toward_cam, 0.65))
	global_position = global_position.lerp(target_pivot, clampf(delta * eff_follow, 0.0, 1.0))
	rotation.y = _yaw
	spring_arm.rotation_degrees.x = _pitch_deg
	spring_arm.spring_length = safe_len
	camera.position.z = maxf(camera.position.z, safe_len)
	camera.fov = _fov + _fov_kick
	camera.rotation_degrees.z = _dodge_roll_deg

	if _trauma > 0.0:
		_trauma = maxf(0.0, _trauma - delta * 3.4)
		var mag := _trauma * _trauma * 0.22
		camera.h_offset = randf_range(-mag, mag)
		camera.v_offset = randf_range(-mag * 0.55, mag * 0.55)
	else:
		camera.h_offset = 0.0
		camera.v_offset = 0.0
