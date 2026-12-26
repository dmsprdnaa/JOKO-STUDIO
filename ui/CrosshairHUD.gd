extends Control
## Crisp pixel-aligned dynamic tactical crosshair with bloom, target color feedback, and reload arc.

var _crosshair_pos: Vector2 = Vector2.ZERO
var _target_enemy: bool = false
var _move_ratio: float = 0.0
var _is_crouching: bool = false
var _is_reloading: bool = false
var _reload_progress: float = 0.0
var _smooth_gap: float = 5.0
var _kick_px: float = 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	visible = false


func set_crosshair_active(active: bool) -> void:
	visible = active
	if active:
		_crosshair_pos = get_viewport().get_mouse_position()
		queue_redraw()


func add_recoil_kick(amount: float = 9.0) -> void:
	_kick_px = minf(16.0, _kick_px + amount)


func update_crosshair_state(
	screen_pos: Vector2,
	is_enemy: bool,
	move_ratio: float,
	is_crouching: bool,
	is_reloading: bool,
	reload_progress: float
) -> void:
	_crosshair_pos = screen_pos
	_target_enemy = is_enemy
	_move_ratio = move_ratio
	_is_crouching = is_crouching
	_is_reloading = is_reloading
	_reload_progress = clampf(reload_progress, 0.0, 1.0)


func _process(delta: float) -> void:
	if not visible:
		return
	var base_gap := 3.0 if _is_crouching else 5.0
	var target_gap := base_gap + clampf(_move_ratio, 0.0, 1.25) * 5.0
	_smooth_gap = lerpf(_smooth_gap, target_gap, clampf(delta * 16.0, 0.0, 1.0))
	_kick_px = move_toward(_kick_px, 0.0, delta * 36.0)
	queue_redraw()


func _draw() -> void:
	var c := Vector2(floorf(_crosshair_pos.x), floorf(_crosshair_pos.y))
	var gap := float(clampi(int(round(_smooth_gap + _kick_px)), 3, 22))
	var tick_len := 6.0
	var outline := Color(0.04, 0.05, 0.05, 0.92)
	var col := Color(1.0, 0.24, 0.22, 1.0) if _target_enemy else Color(0.96, 0.94, 0.80, 0.96)

	var ticks: Array[Rect2] = [
		Rect2(c.x - 1.0, c.y - gap - tick_len, 2.0, tick_len), # Top
		Rect2(c.x - 1.0, c.y + gap, 2.0, tick_len),            # Bottom
		Rect2(c.x - gap - tick_len, c.y - 1.0, tick_len, 2.0), # Left
		Rect2(c.x + gap, c.y - 1.0, tick_len, 2.0),            # Right
	]
	var dot_rect := Rect2(c.x - 1.0, c.y - 1.0, 2.0, 2.0)

	# 1-px dark pixel border behind reticle for instant readability on bright snow/sunlight or dark grass
	for r in ticks:
		draw_rect(Rect2(r.position - Vector2.ONE, r.size + Vector2(2.0, 2.0)), outline, true)
	draw_rect(Rect2(dot_rect.position - Vector2.ONE, dot_rect.size + Vector2(2.0, 2.0)), outline, true)

	for r in ticks:
		draw_rect(r, col, true)
	draw_rect(dot_rect, col, true)

	if _is_reloading:
		var ring_r := gap + 9.0
		draw_arc(c, ring_r, 0.0, TAU, 24, Color(0.05, 0.07, 0.06, 0.72), 3.0, false)
		draw_arc(c, ring_r, -PI * 0.5, -PI * 0.5 + _reload_progress * TAU, 24, Color(1.0, 0.84, 0.30, 0.98), 2.0, false)
