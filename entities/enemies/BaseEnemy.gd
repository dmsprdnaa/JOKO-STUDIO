extends CharacterBody3D
## HD-2D enemy with Runner/Brute archetypes, HDR red eyes, whisker steering, melee telegraph, hit flash, and knockback.

signal killed(enemy_pos: Vector3, enemy_data: Resource)

enum State { CHASE, WINDUP, COOLDOWN }

const RUNNER_TEX: Texture2D = preload("res://assets/sprites/enemies/enemy_runner.png")
const RUNNER_EYES: Texture2D = preload("res://assets/sprites/enemies/enemy_runner_eyes.png")
const BRUTE_TEX: Texture2D = preload("res://assets/sprites/enemies/enemy_brute.png")
const BRUTE_EYES: Texture2D = preload("res://assets/sprites/enemies/enemy_brute_eyes.png")
const STAIN_SCRIPT: Script = preload("res://world/props/GroundStain3D.gd")

@export var data: EnemyData

var _player: Node3D
var _state: State = State.CHASE
var _state_timer: float = 0.0
var _flash_timer: float = 0.0
var _stun_timer: float = 0.0
var _walk_phase: float = 0.0
var _knockback_vel: Vector3 = Vector3.ZERO
var _base_scale: float = 1.0
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _is_dead: bool = false

@onready var col_shape: CollisionShape3D = $CollisionShape3D
@onready var hurtbox_shape: CollisionShape3D = $Hurtbox/HurtboxShape
@onready var health_comp: HealthComponent = $HealthComponent
@onready var body_sprite: Sprite3D = $BodySprite
@onready var eyes_sprite: Sprite3D = $EyesSprite


func _ready() -> void:
	add_to_group("enemies")
	health_comp.died.connect(_on_died)
	if data:
		_apply_data()


func setup(archetype: EnemyData, target_player: Node3D) -> void:
	data = archetype
	_player = target_player
	if is_node_ready():
		_apply_data()


func _apply_data() -> void:
	if data == null:
		return
	health_comp.setup(data.max_hp)
	_base_scale = data.sprite_scale

	var tex := data.body_texture if data.body_texture != null else (BRUTE_TEX if data.is_brute else RUNNER_TEX)
	var eyes := data.eyes_texture if data.eyes_texture != null else (BRUTE_EYES if data.is_brute else RUNNER_EYES)
	body_sprite.texture = tex
	eyes_sprite.texture = eyes
	body_sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	body_sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	body_sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	eyes_sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	eyes_sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	eyes_sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST

	var tex_h := float(tex.get_height())
	var half_h := tex_h * 0.5
	var target_unscaled_h := 1.728 if data.is_brute else 1.536
	var p_size := target_unscaled_h / maxf(tex_h, 1.0)
	body_sprite.pixel_size = p_size
	body_sprite.offset = Vector2(0.0, half_h)
	eyes_sprite.pixel_size = (target_unscaled_h / maxf(float(eyes.get_height()), 1.0)) if eyes != null else p_size
	eyes_sprite.offset = Vector2(0.0, (float(eyes.get_height()) * 0.5) if eyes != null else half_h)
	body_sprite.modulate = data.body_tint
	eyes_sprite.modulate = data.eye_hdr_color

	var cap := CapsuleShape3D.new()
	cap.radius = data.collision_radius
	cap.height = 1.6 if data.is_brute else 1.45
	col_shape.shape = cap
	col_shape.position.y = cap.height * 0.5

	var hcyl := CylinderShape3D.new()
	hcyl.radius = data.hurtbox_radius
	hcyl.height = data.hurtbox_height
	hurtbox_shape.shape = hcyl
	hurtbox_shape.position.y = data.hurtbox_height * 0.5


func take_damage(amount: int, knockback_dir: Vector3 = Vector3.ZERO, knockback_force: float = 9.5) -> void:
	if _is_dead or data == null:
		return
	var kb_scale := clampf(1.0 - data.knockback_resistance, 0.22, 1.0)
	var flat_dir := Vector3(knockback_dir.x, 0.0, knockback_dir.z)
	if flat_dir.length_squared() > 0.001:
		_knockback_vel = flat_dir.normalized() * knockback_force * kb_scale

	_stun_timer = 0.11
	if _state == State.WINDUP:
		_state_timer += 0.12
	_flash_timer = 0.11
	body_sprite.modulate = Color(4.5, 4.5, 4.5, 1.0)
	AudioManager.play_sfx(&"enemy_hit", -2.5)
	_spawn_hit_sparks(global_position + Vector3(0.0, 0.78, 0.0))
	health_comp.take_damage(amount)


func _physics_process(delta: float) -> void:
	if _is_dead or data == null:
		return

	if not is_on_floor():
		velocity.y -= _gravity * delta
	else:
		velocity.y = 0.0

	if _flash_timer > 0.0:
		_flash_timer -= delta
		if _flash_timer <= 0.0 and _state != State.WINDUP:
			body_sprite.modulate = data.body_tint

	_knockback_vel = _knockback_vel.move_toward(Vector3.ZERO, 20.0 * delta)
	if _stun_timer > 0.0:
		_stun_timer -= delta

	var target_vel := Vector3.ZERO
	var dist_to_player := 999.0
	var dir_to_player := Vector3.FORWARD

	if _player and is_instance_valid(_player):
		var delta_vec := _player.global_position - global_position
		delta_vec.y = 0.0
		dist_to_player = delta_vec.length()
		if dist_to_player > 0.001:
			dir_to_player = delta_vec / dist_to_player

	if _stun_timer <= 0.0:
		match _state:
			State.CHASE:
				if _player and is_instance_valid(_player) and dist_to_player <= data.attack_range:
					_enter_windup()
				elif _player and is_instance_valid(_player):
					var steer := _compute_steering(dir_to_player)
					target_vel = steer * data.move_speed
			State.WINDUP:
				_state_timer -= delta
				if _state_timer <= 0.0:
					_perform_attack(dist_to_player)
			State.COOLDOWN:
				_state_timer -= delta
				if _state_timer <= 0.0:
					_state = State.CHASE
					if _flash_timer <= 0.0:
						body_sprite.modulate = data.body_tint
	else:
		# Still apply light separation while stunned so enemies don't stack
		target_vel = _compute_separation_vector() * 1.4

	velocity.x = target_vel.x + _knockback_vel.x
	velocity.z = target_vel.z + _knockback_vel.z
	move_and_slide()

	_update_visual_anim(delta, dir_to_player)


func _compute_steering(desired_dir: Vector3) -> Vector3:
	var steer := desired_dir
	var space := get_world_3d().direct_space_state
	var origin := global_position + Vector3(0.0, 0.55, 0.0)
	var ray_len := 1.55

	var center_hit := _cast_obstacle(space, origin, desired_dir, ray_len)
	var left_dir := desired_dir.rotated(Vector3.UP, deg_to_rad(38.0))
	var right_dir := desired_dir.rotated(Vector3.UP, deg_to_rad(-38.0))
	var left_hit := _cast_obstacle(space, origin, left_dir, ray_len)
	var right_hit := _cast_obstacle(space, origin, right_dir, ray_len)

	if center_hit:
		if not left_hit and right_hit:
			steer = left_dir
		elif not right_hit and left_hit:
			steer = right_dir
		elif not left_hit and not right_hit:
			var side := 1.0 if (get_instance_id() % 2 == 0) else -1.0
			steer = desired_dir.rotated(Vector3.UP, deg_to_rad(52.0 * side))
		else:
			steer = desired_dir.rotated(Vector3.UP, deg_to_rad(85.0))
	elif left_hit and not right_hit:
		steer = (desired_dir + right_dir * 0.65).normalized()
	elif right_hit and not left_hit:
		steer = (desired_dir + left_dir * 0.65).normalized()

	var sep := _compute_separation_vector()
	var combined := steer + sep * 1.45
	combined.y = 0.0
	if combined.length_squared() > 0.001:
		return combined.normalized()
	return steer


func _compute_separation_vector() -> Vector3:
	var sep := Vector3.ZERO
	var min_sep := 1.4
	for other in get_tree().get_nodes_in_group("enemies"):
		if other == self or not (other is Node3D):
			continue
		var diff := global_position - (other as Node3D).global_position
		diff.y = 0.0
		var d := diff.length()
		if d < min_sep:
			if d < 0.01:
				var ang := float(get_instance_id() % 6) * 1.047
				sep += Vector3(cos(ang), 0.0, sin(ang))
			else:
				sep += (diff / d) * ((min_sep - d) / min_sep) * 1.6
	return sep


func _cast_obstacle(space: PhysicsDirectSpaceState3D, origin: Vector3, dir: Vector3, length: float) -> bool:
	var query := PhysicsRayQueryParameters3D.create(origin, origin + dir * length, 65, [get_rid()])
	return not space.intersect_ray(query).is_empty()


func _enter_windup() -> void:
	_state = State.WINDUP
	_state_timer = data.windup_duration
	AudioManager.play_sfx(&"enemy_growl", -5.5)
	if _flash_timer <= 0.0:
		body_sprite.modulate = Color(1.85, 0.65, 0.42, 1.0)


func _perform_attack(dist_to_player: float) -> void:
	if _player and is_instance_valid(_player) and dist_to_player <= data.attack_range + 0.55:
		if _player.has_method("take_damage"):
			_player.take_damage(data.attack_damage)
	_state = State.COOLDOWN
	_state_timer = data.attack_cooldown
	if _flash_timer <= 0.0:
		body_sprite.modulate = data.body_tint


func _update_visual_anim(delta: float, dir_to_player: Vector3) -> void:
	var hspeed := Vector2(velocity.x, velocity.z).length()
	var bob_y := 0.0
	var tilt := 0.0
	var sx := _base_scale
	var sy := _base_scale

	if _state == State.WINDUP:
		sx = _base_scale * 1.15
		sy = _base_scale * 0.86
	elif hspeed > 0.25:
		_walk_phase += delta * (11.5 if not data.is_brute else 7.8)
		bob_y = absf(sin(_walk_phase)) * (0.075 if not data.is_brute else 0.05)
		tilt = sin(_walk_phase) * 4.0

	var cam := get_viewport().get_camera_3d()
	var cam_right := Vector3.RIGHT
	if cam:
		var cr := Vector3(cam.global_transform.basis.x.x, 0.0, cam.global_transform.basis.x.z)
		if cr.length_squared() > 0.0001:
			cam_right = cr.normalized()
	var side_dot := dir_to_player.dot(cam_right)
	if absf(side_dot) > 0.08:
		body_sprite.flip_h = side_dot < 0.0
	eyes_sprite.flip_h = body_sprite.flip_h

	body_sprite.position.y = 0.02 + bob_y
	eyes_sprite.position.y = body_sprite.position.y
	body_sprite.rotation_degrees.z = lerpf(body_sprite.rotation_degrees.z, tilt, clampf(delta * 14.0, 0.0, 1.0))
	eyes_sprite.rotation_degrees.z = body_sprite.rotation_degrees.z
	body_sprite.scale = body_sprite.scale.lerp(Vector3(sx, sy, 1.0), clampf(delta * 16.0, 0.0, 1.0))
	eyes_sprite.scale = body_sprite.scale


func _spawn_hit_sparks(pos: Vector3) -> void:
	var parent_node := get_parent()
	if parent_node == null:
		return
	var p := CPUParticles3D.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1.0, 0.35, 0.25, 1.0)
	var bm := BoxMesh.new()
	bm.size = Vector3(0.08, 0.08, 0.08)
	bm.material = mat
	p.mesh = bm
	p.amount = 6
	p.lifetime = 0.28
	p.one_shot = true
	p.explosiveness = 0.9
	p.direction = Vector3(0.0, 1.0, 0.0)
	p.spread = 80.0
	p.initial_velocity_min = 1.6
	p.initial_velocity_max = 3.2
	p.gravity = Vector3(0.0, -7.5, 0.0)
	parent_node.add_child(p)
	p.global_position = pos
	p.emitting = true
	get_tree().create_timer(0.45).timeout.connect(p.queue_free)


func _on_died() -> void:
	if _is_dead:
		return
	_is_dead = true
	AudioManager.play_sfx(&"enemy_die", -2.5)
	_spawn_death_burst(global_position + Vector3(0.0, 0.65, 0.0))
	_spawn_ground_stain(global_position)
	killed.emit(global_position, data)
	queue_free()


func _spawn_ground_stain(pos: Vector3) -> void:
	var parent_node := get_parent()
	if parent_node == null:
		return
	var stain := Node3D.new()
	stain.set_script(STAIN_SCRIPT)
	parent_node.add_child(stain)
	stain.setup(pos, data != null and data.is_brute)


func _spawn_death_burst(pos: Vector3) -> void:
	var parent_node := get_parent()
	if parent_node == null:
		return
	var p := CPUParticles3D.new()
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.48, 0.14, 0.18, 0.95)
	mat.roughness = 0.9
	var bm := BoxMesh.new()
	bm.size = Vector3(0.14, 0.14, 0.14)
	bm.material = mat
	p.mesh = bm
	p.amount = 14 if (data and data.is_brute) else 9
	p.lifetime = 0.45
	p.one_shot = true
	p.explosiveness = 0.92
	p.direction = Vector3(0.0, 1.0, 0.0)
	p.spread = 85.0
	p.initial_velocity_min = 2.0
	p.initial_velocity_max = 4.4
	p.gravity = Vector3(0.0, -8.0, 0.0)
	parent_node.add_child(p)
	p.global_position = pos
	p.emitting = true
	get_tree().create_timer(0.7).timeout.connect(p.queue_free)
