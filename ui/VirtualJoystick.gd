class_name TouchStickControl
extends Control
## Multi-touch virtual joystick with floating anchor, deadzone, optional twin-stick fire threshold ring, and desktop mouse fallback.

signal stick_updated(output: Vector2, is_active: bool, in_fire_zone: bool)

@export var is_floating: bool = true
@export var base_radius: float = 58.0
@export var knob_radius: float = 24.0
@export var deadzone: float = 0.12
@export var show_fire_ring: bool = false
@export var fire_threshold: float = 0.60
@export var show_sprint_ring: bool = false
@export var sprint_threshold: float = 0.56
@export var is_aim_stick: bool = false

var output: Vector2 = Vector2.ZERO
var magnitude: float = 0.0
var is_active: bool = false

var _touch_index: int = -1
var _mouse_active: bool = false
var _base_center: Vector2 = Vector2.ZERO
var _knob_offset: Vector2 = Vector2.ZERO


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	_reset_rest_position()
	resized.connect(_reset_rest_position)


func reset_stick() -> void:
	_touch_index = -1
	_mouse_active = false
	is_active = false
	output = Vector2.ZERO
	magnitude = 0.0
	_knob_offset = Vector2.ZERO
	_reset_rest_position()
	stick_updated.emit(Vector2.ZERO, false, false)
	queue_redraw()


func _reset_rest_position() -> void:
	if is_aim_stick:
		_base_center = Vector2(size.x - base_radius - 28.0, size.y - base_radius - 26.0)
	else:
		_base_center = Vector2(base_radius + 28.0, size.y - base_radius - 26.0)
	queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var st := event as InputEventScreenTouch
		if st.pressed:
			if _touch_index == -1 and Rect2(Vector2.ZERO, size).has_point(st.position):
				_touch_index = st.index
				is_active = true
				if is_floating:
					_base_center = _clamp_base_center(st.position)
				_update_from_point(st.position)
				accept_event()
		else:
			if st.index == _touch_index:
				reset_stick()
				accept_event()
		return

	if event is InputEventScreenDrag:
		var sd := event as InputEventScreenDrag
		if sd.index == _touch_index:
			_update_from_point(sd.position)
			accept_event()
		return

	# Desktop testing fallback when emulate_touch_from_mouse is disabled
	if ProjectSettings.get_setting("input_devices/pointing/emulate_touch_from_mouse", false):
		return

	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT and mb.device != -1:
			if mb.pressed and Rect2(Vector2.ZERO, size).has_point(mb.position):
				_mouse_active = true
				is_active = true
				if is_floating:
					_base_center = _clamp_base_center(mb.position)
				_update_from_point(mb.position)
				accept_event()
			elif not mb.pressed and _mouse_active:
				reset_stick()
				accept_event()
		return

	if event is InputEventMouseMotion and _mouse_active:
		var mm := event as InputEventMouseMotion
		if mm.device != -1:
			_update_from_point(mm.position)
			accept_event()


func _clamp_base_center(pt: Vector2) -> Vector2:
	var pad := base_radius + 8.0
	return Vector2(
		clampf(pt.x, pad, maxf(pad, size.x - pad)),
		clampf(pt.y, pad, maxf(pad, size.y - pad))
	)


func _update_from_point(pt: Vector2) -> void:
	var delta := pt - _base_center
	var raw_len := delta.length()
	var clamped := delta.limit_length(base_radius)
	_knob_offset = clamped
	var norm_mag := clampf(raw_len / maxf(base_radius, 1.0), 0.0, 1.0)

	if norm_mag < deadzone:
		magnitude = 0.0
		output = Vector2.ZERO
	else:
		magnitude = clampf((norm_mag - deadzone) / maxf(1.0 - deadzone, 0.01), 0.0, 1.0)
		output = delta.normalized() * magnitude

	stick_updated.emit(output, true, is_in_fire_zone())
	queue_redraw()


func is_in_fire_zone() -> bool:
	return show_fire_ring and is_active and magnitude >= fire_threshold


func _draw() -> void:
	var firing := is_in_fire_zone()
	var base_fill := Color(0.05, 0.07, 0.06, 0.42 if not is_active else 0.62)
	var base_border := Color(0.45, 0.56, 0.48, 0.55)
	if firing:
		base_border = Color(0.98, 0.46, 0.28, 0.92)
	elif is_active:
		base_border = Color(0.88, 0.82, 0.48, 0.78)

	draw_circle(_base_center, base_radius, base_fill)
	draw_arc(_base_center, base_radius, 0.0, TAU, 40, base_border, 2.0, true)

	if show_fire_ring:
		var ring_r := base_radius * (deadzone + fire_threshold * (1.0 - deadzone))
		var ring_col := Color(0.98, 0.42, 0.26, 0.72 if firing else 0.26)
		draw_arc(_base_center, ring_r, 0.0, TAU, 36, ring_col, 1.5, true)
	elif show_sprint_ring:
		var s_ring_r := base_radius * (deadzone + sprint_threshold * (1.0 - deadzone))
		var sprinting := is_active and magnitude >= sprint_threshold
		var s_col := Color(0.56, 0.94, 0.66, 0.76 if sprinting else 0.28)
		draw_arc(_base_center, s_ring_r, 0.0, TAU, 36, s_col, 1.5, true)

	# Subtle geometric center marks
	var c := _base_center
	var mark_col := Color(0.75, 0.82, 0.76, 0.24)
	if is_aim_stick:
		draw_line(c + Vector2(-8, 0), c + Vector2(8, 0), mark_col, 1.5)
		draw_line(c + Vector2(0, -8), c + Vector2(0, 8), mark_col, 1.5)
	else:
		draw_arc(c, base_radius * 0.35, 0.0, TAU, 24, mark_col, 1.0, true)

	# Knob
	var knob_pos := _base_center + _knob_offset
	var knob_col := Color(0.96, 0.48, 0.30, 0.88) if firing else Color(0.76, 0.86, 0.78, 0.78 if is_active else 0.48)
	draw_circle(knob_pos, knob_radius, Color(0.10, 0.14, 0.11, 0.82))
	draw_arc(knob_pos, knob_radius, 0.0, TAU, 28, knob_col, 2.2, true)
	draw_circle(knob_pos, knob_radius * 0.42, knob_col)
