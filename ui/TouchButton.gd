class_name TouchButton
extends Control
## Multi-touch circular geometric button supporting instant trigger, tap-vs-hold differentiation, and minimal icons.

signal triggered
signal tapped
signal held(delta: float)

enum IconType { DODGE, RELOAD, FLASHLIGHT, PAUSE, ROTATE_LEFT, ROTATE_RIGHT, CAMERA_RESET, JUMP, CROUCH }

const HOLD_THRESHOLD_SEC: float = 0.22

@export var label_text: String = "DODGE"
@export var icon_type: IconType = IconType.DODGE
@export var radius: float = 31.0

var is_enabled: bool = true
var is_highlighted: bool = false
var is_lit: bool = false

var _touch_index: int = -1
var _pressed: bool = false
var _hold_time: float = 0.0
var _pulse_t: float = 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	custom_minimum_size = Vector2(radius * 2.0 + 10.0, radius * 2.0 + 18.0)


func reset_button() -> void:
	_touch_index = -1
	_pressed = false
	_hold_time = 0.0
	queue_redraw()


func _process(delta: float) -> void:
	if is_highlighted:
		_pulse_t += delta * 6.0
		queue_redraw()
	if _pressed and is_enabled:
		_hold_time += delta
		if _hold_time >= HOLD_THRESHOLD_SEC:
			held.emit(delta)


func set_visual_state(enabled: bool, highlighted: bool = false, lit: bool = false) -> void:
	if is_enabled != enabled or is_highlighted != highlighted or is_lit != lit:
		is_enabled = enabled
		is_highlighted = highlighted
		is_lit = lit
		queue_redraw()


func set_contextual_display(new_label: String, new_icon: IconType) -> void:
	if label_text != new_label or icon_type != new_icon:
		label_text = new_label
		icon_type = new_icon
		queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var st := event as InputEventScreenTouch
		if st.pressed and _touch_index == -1 and Rect2(Vector2.ZERO, size).has_point(st.position):
			_touch_index = st.index
			_pressed = true
			_hold_time = 0.0
			queue_redraw()
			if is_enabled:
				triggered.emit()
			accept_event()
		elif not st.pressed and st.index == _touch_index:
			var was_tap := _hold_time < HOLD_THRESHOLD_SEC
			_touch_index = -1
			_pressed = false
			_hold_time = 0.0
			queue_redraw()
			if was_tap and is_enabled:
				tapped.emit()
			accept_event()
		return

	if ProjectSettings.get_setting("input_devices/pointing/emulate_touch_from_mouse", false):
		return

	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT and mb.device != -1:
			if mb.pressed and Rect2(Vector2.ZERO, size).has_point(mb.position):
				_pressed = true
				_hold_time = 0.0
				queue_redraw()
				if is_enabled:
					triggered.emit()
				accept_event()
			elif not mb.pressed and _pressed:
				var was_tap := _hold_time < HOLD_THRESHOLD_SEC
				_pressed = false
				_hold_time = 0.0
				queue_redraw()
				if was_tap and is_enabled:
					tapped.emit()
				accept_event()


func _draw() -> void:
	var c := Vector2(size.x * 0.5, radius + 4.0)
	var alpha := 1.0 if is_enabled else 0.42
	var bg_col := Color(0.06, 0.08, 0.07, 0.72 * alpha)
	var border_col := Color(0.46, 0.58, 0.49, 0.85 * alpha)
	var icon_col := Color(0.90, 0.95, 0.90, alpha)

	if _pressed:
		bg_col = Color(0.16, 0.22, 0.17, 0.88)
		border_col = Color(0.98, 0.86, 0.48, 0.95)
	elif is_highlighted:
		var p := 0.5 + 0.5 * sin(_pulse_t)
		border_col = Color(1.0, 0.76, 0.28, 0.65 + p * 0.35)
		icon_col = Color(1.0, 0.86, 0.42, 1.0)
	elif is_lit:
		border_col = Color(0.98, 0.84, 0.38, 0.92)
		icon_col = Color(1.0, 0.90, 0.48, 1.0)

	draw_circle(c, radius, bg_col)
	draw_arc(c, radius, 0.0, TAU, 32, border_col, 2.0, true)

	match icon_type:
		IconType.DODGE:
			draw_arc(c, 9.5, -0.35, PI * 1.45, 22, icon_col, 2.2, true)
			var roll_tip := c + Vector2(cos(PI * 1.45), sin(PI * 1.45)) * 9.5
			draw_line(roll_tip, roll_tip + Vector2(5.0, -1.5), icon_col, 2.2)
			draw_line(roll_tip, roll_tip + Vector2(1.0, 5.0), icon_col, 2.2)
		IconType.RELOAD:
			draw_arc(c, 10.0, -0.4, PI * 1.45, 20, icon_col, 2.2, true)
			var tip := c + Vector2(cos(-0.4), sin(-0.4)) * 10.0
			draw_line(tip, tip + Vector2(-5.0, -2.0), icon_col, 2.0)
			draw_line(tip, tip + Vector2(-1.0, 5.0), icon_col, 2.0)
		IconType.FLASHLIGHT:
			draw_rect(Rect2(c + Vector2(-10.0, -3.5), Vector2(8.0, 7.0)), icon_col, false, 1.8)
			draw_line(c + Vector2(-2.0, -3.5), c + Vector2(8.0, -8.0), icon_col, 1.8)
			draw_line(c + Vector2(-2.0, 3.5), c + Vector2(8.0, 8.0), icon_col, 1.8)
			draw_line(c + Vector2(8.0, -8.0), c + Vector2(8.0, 8.0), icon_col, 1.8)
		IconType.PAUSE:
			draw_rect(Rect2(c + Vector2(-6.0, -7.0), Vector2(4.0, 14.0)), icon_col, true)
			draw_rect(Rect2(c + Vector2(2.0, -7.0), Vector2(4.0, 14.0)), icon_col, true)
		IconType.ROTATE_LEFT:
			draw_arc(c, 8.5, 0.4, PI * 1.55, 18, icon_col, 2.0, true)
			var tip_l := c + Vector2(cos(PI * 1.55), sin(PI * 1.55)) * 8.5
			draw_line(tip_l, tip_l + Vector2(-4.5, 2.5), icon_col, 2.0)
			draw_line(tip_l, tip_l + Vector2(1.5, 4.5), icon_col, 2.0)
		IconType.ROTATE_RIGHT:
			draw_arc(c, 8.5, -PI * 0.55, PI * 0.6, 18, icon_col, 2.0, true)
			var tip_r := c + Vector2(cos(-PI * 0.55), sin(-PI * 0.55)) * 8.5
			draw_line(tip_r, tip_r + Vector2(4.5, 2.5), icon_col, 2.0)
			draw_line(tip_r, tip_r + Vector2(-1.5, 4.5), icon_col, 2.0)
		IconType.CAMERA_RESET:
			draw_arc(c, 7.0, 0.0, TAU, 20, icon_col, 1.6, true)
			draw_line(c + Vector2(0.0, -10.0), c + Vector2(0.0, -4.0), icon_col, 1.8)
			draw_circle(c, 2.2, icon_col)
		IconType.JUMP:
			draw_line(c + Vector2(0.0, 7.0), c + Vector2(0.0, -8.0), icon_col, 2.2)
			draw_line(c + Vector2(-7.0, -2.0), c + Vector2(0.0, -9.0), icon_col, 2.2)
			draw_line(c + Vector2(7.0, -2.0), c + Vector2(0.0, -9.0), icon_col, 2.2)
			draw_line(c + Vector2(-6.0, 9.0), c + Vector2(6.0, 9.0), icon_col, 1.8)
		IconType.CROUCH:
			draw_line(c + Vector2(-7.0, -6.0), c + Vector2(0.0, 1.0), icon_col, 2.2)
			draw_line(c + Vector2(7.0, -6.0), c + Vector2(0.0, 1.0), icon_col, 2.2)
			draw_line(c + Vector2(-8.0, 7.0), c + Vector2(8.0, 7.0), icon_col, 2.2)

	var font := ThemeDB.fallback_font
	if font and label_text != "":
		var fs := 10
		var tsize := font.get_string_size(label_text, HORIZONTAL_ALIGNMENT_CENTER, -1, fs)
		var pos := Vector2((size.x - tsize.x) * 0.5, radius * 2.0 + 15.0)
		draw_string(font, pos, label_text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, icon_col)
