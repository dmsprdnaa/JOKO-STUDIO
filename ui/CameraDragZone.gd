class_name CameraDragZone
extends Control
## Multi-touch upper-screen camera drag zone supporting 1-finger yaw/pitch orbit with inertia and 2-finger pinch zoom.

var _camera_rig: CameraRig
var _touches: Dictionary = {} # int index -> Vector2 pos
var _prev_pinch_dist: float = 0.0
var _yaw_inertia: float = 0.0
var _mouse_dragging: bool = false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP


func bind_camera_rig(rig: CameraRig) -> void:
	_camera_rig = rig


func reset_zone() -> void:
	_touches.clear()
	_prev_pinch_dist = 0.0
	_yaw_inertia = 0.0
	_mouse_dragging = false


func _process(delta: float) -> void:
	if _camera_rig == null or not _camera_rig.orbit_enabled:
		_yaw_inertia = 0.0
		return
	if _touches.is_empty() and not _mouse_dragging and absf(_yaw_inertia) > 0.015:
		_camera_rig.rotate_yaw(_yaw_inertia * delta)
		_yaw_inertia = lerpf(_yaw_inertia, 0.0, clampf(delta * 7.5, 0.0, 1.0))


func _gui_input(event: InputEvent) -> void:
	if _camera_rig == null or not _camera_rig.orbit_enabled:
		return

	if event is InputEventScreenTouch:
		var st := event as InputEventScreenTouch
		if st.pressed:
			if _touches.size() < 2 and Rect2(Vector2.ZERO, size).has_point(st.position):
				_touches[st.index] = st.position
				_yaw_inertia = 0.0
				if _touches.size() == 2:
					_prev_pinch_dist = _compute_pinch_dist()
				accept_event()
		elif _touches.has(st.index):
			_touches.erase(st.index)
			if _touches.size() < 2:
				_prev_pinch_dist = 0.0
			accept_event()
		return

	if event is InputEventScreenDrag:
		var sd := event as InputEventScreenDrag
		if not _touches.has(sd.index):
			return
		_touches[sd.index] = sd.position
		var vp_size := get_viewport_rect().size
		var vp_w := maxf(vp_size.x, 320.0)
		var vp_h := maxf(vp_size.y, 200.0)

		if _touches.size() == 1:
			var dyaw := -(sd.relative.x / vp_w) * PI * 1.45
			var dpitch := -(sd.relative.y / vp_h) * 38.0
			_camera_rig.rotate_yaw(dyaw)
			_camera_rig.adjust_pitch(dpitch)
			var dt := maxf(get_process_delta_time(), 0.008)
			_yaw_inertia = clampf(lerpf(_yaw_inertia, dyaw / dt, 0.45), -5.0, 5.0)
		elif _touches.size() == 2:
			var dist := _compute_pinch_dist()
			if _prev_pinch_dist > 10.0:
				var delta_zoom := -((dist - _prev_pinch_dist) / vp_w) * 14.0
				_camera_rig.adjust_zoom(delta_zoom)
			_prev_pinch_dist = dist
			_yaw_inertia = 0.0
		accept_event()
		return

	# Desktop mouse fallback when testing mobile controls on PC with emulate_touch_from_mouse disabled
	if ProjectSettings.get_setting("input_devices/pointing/emulate_touch_from_mouse", false):
		return

	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT and mb.device != -1:
			if mb.pressed and Rect2(Vector2.ZERO, size).has_point(mb.position):
				_mouse_dragging = true
				_yaw_inertia = 0.0
				accept_event()
			elif not mb.pressed and _mouse_dragging:
				_mouse_dragging = false
				accept_event()
	elif event is InputEventMouseMotion and _mouse_dragging:
		var mm := event as InputEventMouseMotion
		if mm.device != -1:
			var vp_size := get_viewport_rect().size
			var dyaw := -(mm.relative.x / maxf(vp_size.x, 320.0)) * PI * 1.45
			var dpitch := -(mm.relative.y / maxf(vp_size.y, 200.0)) * 38.0
			_camera_rig.rotate_yaw(dyaw)
			_camera_rig.adjust_pitch(dpitch)
			var dt := maxf(get_process_delta_time(), 0.008)
			_yaw_inertia = clampf(lerpf(_yaw_inertia, dyaw / dt, 0.45), -5.0, 5.0)
			accept_event()


func _compute_pinch_dist() -> float:
	if _touches.size() < 2:
		return 0.0
	var keys := _touches.keys()
	var p0: Vector2 = _touches[keys[0]]
	var p1: Vector2 = _touches[keys[1]]
	return p0.distance_to(p1)
