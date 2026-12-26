extends Node
## Wave Manager handling Resource-based wave progression, intermission countdown, endless mode, and supply drops.

signal wave_started(wave_num: int, total_waves: int, title: String, atmosphere_preset: int, is_endless: bool)
signal wave_cleared(wave_num: int, next_wave_num: int, intermission_sec: float)
signal intermission_tick(seconds_left: float, completed_wave: int)
signal enemy_count_changed(alive_and_pending: int, total_kills: int)
signal campaign_victory(total_kills: int)

const BASE_ENEMY_SCENE: PackedScene = preload("res://entities/enemies/BaseEnemy.tscn")
const RUNNER_DATA: EnemyData = preload("res://entities/enemies/RunnerData.tres")
const BRUTE_DATA: EnemyData = preload("res://entities/enemies/BruteData.tres")
const PICKUP_SCENE: PackedScene = preload("res://world/props/Pickup.tscn")

const WAVE_RESOURCES: Array[WaveData] = [
	preload("res://world/arena/waves/Wave1.tres"),
	preload("res://world/arena/waves/Wave2.tres"),
	preload("res://world/arena/waves/Wave3.tres"),
]

const SPAWN_POINTS: Array[Vector3] = [
	Vector3(-12.5, 0.1, -12.5),
	Vector3(0.0, 0.1, -13.0),
	Vector3(12.5, 0.1, -12.5),
	Vector3(-13.0, 0.1, 0.0),
	Vector3(13.0, 0.1, 0.0),
	Vector3(-12.5, 0.1, 12.5),
	Vector3(0.0, 0.1, 13.0),
	Vector3(12.5, 0.1, 12.5),
	Vector3(-7.0, 0.1, -13.0),
	Vector3(7.0, 0.1, -13.0),
	Vector3(-7.0, 0.1, 13.0),
	Vector3(7.0, 0.1, 13.0),
]

@export var intermission_duration: float = 8.0

var current_wave_num: int = 0
var total_kills: int = 0
var is_endless_mode: bool = false

var _player: Node3D
var _entities_root: Node3D
var _active_wave: WaveData
var _spawn_queue: Array[EnemyData] = []
var _alive_enemies: int = 0
var _spawn_timer: float = 0.0
var _in_intermission: bool = false
var _intermission_timer: float = 0.0
var _campaign_finished: bool = false
var _stopped: bool = false


func initialize(target_player: Node3D, entities_parent: Node3D) -> void:
	_player = target_player
	_entities_root = entities_parent
	_spawn_queue.clear()
	_active_wave = null
	_alive_enemies = 0
	_spawn_timer = 0.0
	_in_intermission = false
	_intermission_timer = 0.0
	_stopped = false
	_campaign_finished = false
	is_endless_mode = false
	total_kills = 0
	current_wave_num = 0
	_start_wave_index(0)


func stop_waves() -> void:
	_stopped = true
	_in_intermission = false


func reset_idle() -> void:
	_stopped = true
	_in_intermission = false
	_campaign_finished = false
	is_endless_mode = false
	_spawn_queue.clear()
	_active_wave = null
	_alive_enemies = 0
	_intermission_timer = 0.0
	current_wave_num = 0
	total_kills = 0


func start_endless_mode() -> void:
	is_endless_mode = true
	_campaign_finished = false
	_stopped = false
	_begin_intermission_or_next(current_wave_num + 1, true)


func _process(delta: float) -> void:
	if _stopped or _campaign_finished:
		return

	if _in_intermission:
		_intermission_timer -= delta
		intermission_tick.emit(maxf(0.0, _intermission_timer), current_wave_num)
		if _intermission_timer <= 0.0:
			_in_intermission = false
			_start_next_wave()
		return

	if _active_wave == null:
		return

	if not _spawn_queue.is_empty() and _alive_enemies < _active_wave.max_concurrent:
		_spawn_timer -= delta
		if _spawn_timer <= 0.0:
			_spawn_next_enemy()
			_spawn_timer = _active_wave.spawn_interval


func _start_wave_index(idx: int) -> void:
	_active_wave = WAVE_RESOURCES[idx]
	current_wave_num = _active_wave.wave_number
	_queue_wave_enemies(_active_wave)
	wave_started.emit(
		current_wave_num,
		WAVE_RESOURCES.size(),
		_active_wave.wave_title,
		_active_wave.atmosphere_preset,
		false
	)
	_emit_enemy_count()


func _start_next_wave() -> void:
	if not is_endless_mode and current_wave_num < WAVE_RESOURCES.size():
		_start_wave_index(current_wave_num)
		return

	# Procedural escalating endless wave beyond Wave 3
	var next_num := current_wave_num + 1
	var w := WaveData.new()
	w.wave_number = next_num
	w.atmosphere_preset = (next_num - 1) % 3
	w.wave_title = "Gelombang %d (Endless)" % next_num
	w.runner_count = 6 + next_num * 2
	w.brute_count = 2 + next_num
	w.spawn_interval = maxf(0.65, 1.05 - float(next_num - 3) * 0.06)
	w.max_concurrent = mini(14, 7 + (next_num - 3))

	_active_wave = w
	current_wave_num = next_num
	_queue_wave_enemies(w)
	wave_started.emit(current_wave_num, WAVE_RESOURCES.size(), w.wave_title, w.atmosphere_preset, true)
	_emit_enemy_count()


func _queue_wave_enemies(w: WaveData) -> void:
	_spawn_queue.clear()
	for i in range(w.runner_count):
		_spawn_queue.append(RUNNER_DATA)
	for i in range(w.brute_count):
		_spawn_queue.append(BRUTE_DATA)
	_spawn_queue.shuffle()
	_spawn_timer = 0.65


func _spawn_next_enemy() -> void:
	if _spawn_queue.is_empty() or _entities_root == null:
		return
	var archetype: EnemyData = _spawn_queue.pop_back()
	var enemy := BASE_ENEMY_SCENE.instantiate()
	var pos := _pick_far_spawn_point()
	enemy.position = pos
	_entities_root.add_child(enemy)
	enemy.setup(archetype, _player)
	enemy.killed.connect(_on_enemy_killed)
	_alive_enemies += 1
	_emit_enemy_count()


func _pick_far_spawn_point() -> Vector3:
	var candidates: Array[Vector3] = []
	for pt in SPAWN_POINTS:
		if _player and is_instance_valid(_player):
			if pt.distance_to(_player.global_position) >= 8.5:
				candidates.append(pt)
		else:
			candidates.append(pt)
	if candidates.is_empty():
		return SPAWN_POINTS[randi() % SPAWN_POINTS.size()]
	return candidates[randi() % candidates.size()]


func _on_enemy_killed(enemy_pos: Vector3, enemy_data: Resource) -> void:
	_alive_enemies = maxi(0, _alive_enemies - 1)
	total_kills += 1

	# Roll supply drop on enemy death
	var drop_chance := 0.28
	if enemy_data is EnemyData:
		drop_chance = (enemy_data as EnemyData).drop_chance
	if randf() <= drop_chance:
		var drop_type := 1 if (_player and _player.get("hp") != null and int(_player.get("hp")) < 65 and randf() < 0.45) else 0
		_spawn_pickup(enemy_pos + Vector3(0.0, 0.05, 0.0), drop_type)

	_emit_enemy_count()

	if _alive_enemies == 0 and _spawn_queue.is_empty() and not _stopped:
		if not is_endless_mode and current_wave_num >= WAVE_RESOURCES.size():
			_campaign_finished = true
			campaign_victory.emit(total_kills)
		else:
			_begin_intermission_or_next(current_wave_num + 1, false)


func _begin_intermission_or_next(next_wave: int, immediate_short: bool) -> void:
	_in_intermission = true
	_intermission_timer = 2.0 if immediate_short else intermission_duration
	_spawn_intermission_supplies()
	wave_cleared.emit(current_wave_num, next_wave, _intermission_timer)


func _spawn_intermission_supplies() -> void:
	# Always guarantee 1 ammo crate along central trail/cover, plus a 2nd crate or medkit if HP < 75
	_spawn_pickup(Vector3(randf_range(-3.2, 3.2), 0.05, randf_range(-1.4, 2.2)), 0)
	var player_low := false
	if _player and _player.get("hp") != null and _player.get("max_hp") != null:
		player_low = float(_player.get("hp")) < float(_player.get("max_hp")) * 0.75
	_spawn_pickup(Vector3(randf_range(-4.0, 4.0), 0.05, randf_range(-2.0, 3.0)), 1 if player_low else 0)


func _spawn_pickup(world_pos: Vector3, pickup_type: int) -> void:
	if _entities_root == null:
		return
	var p := PICKUP_SCENE.instantiate()
	p.position = Vector3(clampf(world_pos.x, -12.5, 12.5), 0.05, clampf(world_pos.z, -12.5, 12.5))
	_entities_root.add_child(p)
	p.setup(pickup_type)


func _emit_enemy_count() -> void:
	enemy_count_changed.emit(_alive_enemies + _spawn_queue.size(), total_kills)
