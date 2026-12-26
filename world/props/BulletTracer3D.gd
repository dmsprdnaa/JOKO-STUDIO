extends Node3D
## Fast HDR bullet projectile with frame-to-frame swept raycast + radius check (anti-tunneling) and impact spark.

@export var speed: float = 68.0
@export var max_range: float = 34.0
@export var knockback_force: float = 9.5

var _dir: Vector3 = Vector3.FORWARD
var _dist_left: float = 34.0
var _damage: int = 38
var _shooter_rid: RID
var _cur_pos: Vector3 = Vector3.ZERO
var _impacting: bool = false
var _spark_timer: float = 0.0
var _launched: bool = false

var _muzzle_pos: Vector3 = Vector3.ZERO
var _muzzle_anchor: Node3D = null
var _beam: MeshInstance3D
var _beam_mesh: BoxMesh
var _spark: MeshInstance3D
var _just_launched: bool = false
var _elapsed_sec: float = 0.0

const FULL_BEAM_LEN: float = 0.88
const INITIAL_BEAM_LEN: float = 0.48


func launch_projectile(
	ray_origin: Vector3,
	muzzle_visual_pos: Vector3,
	aim_dir: Vector3,
	damage: int,
	shooter_rid: RID,
	muzzle_anchor: Node3D = null
) -> void:
	_cur_pos = ray_origin
	_muzzle_pos = muzzle_visual_pos
	_muzzle_anchor = muzzle_anchor
	_dir = aim_dir.normalized()
	if _dir.length_squared() < 0.001:
		_dir = Vector3.FORWARD
	_damage = damage
	_shooter_rid = shooter_rid
	_dist_left = max_range
	_launched = true
	_just_launched = true
	add_to_group("projectiles")

	var beam_mat := StandardMaterial3D.new()
	beam_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	beam_mat.albedo_color = Color(1.0, 0.95, 0.65, 1.0)
	beam_mat.emission_enabled = true
	beam_mat.emission = Color(1.0, 0.88, 0.42, 1.0)
	beam_mat.emission_energy_multiplier = 3.8

	_beam_mesh = BoxMesh.new()
	_beam_mesh.size = Vector3(0.032, 0.032, INITIAL_BEAM_LEN)
	_beam_mesh.material = beam_mat

	_beam = MeshInstance3D.new()
	_beam.mesh = _beam_mesh
	_beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_beam)

	# Anchor tracer tail flush at Muzzle on launch frame
	global_position = _muzzle_pos + _dir * (INITIAL_BEAM_LEN * 0.5)
	var up_ref := Vector3.UP if absf(_dir.dot(Vector3.UP)) < 0.98 else Vector3.FORWARD
	_beam.look_at(global_position + _dir * 2.0, up_ref)

	# Perform immediate short hit-detection sweep, keeping frame-0 visual tail flush at Muzzle
	_step_projectile(0.016, true)


func _physics_process(delta: float) -> void:
	if not _launched:
		return
	if _just_launched:
		_just_launched = false
		return
	if not _impacting:
		_elapsed_sec += delta
		_step_projectile(delta)
	else:
		_spark_timer -= delta
		if _spark_timer <= 0.0:
			queue_free()
		elif _spark:
			var s := clampf(_spark_timer / 0.11, 0.0, 1.0)
			_spark.scale = Vector3.ONE * s


func _step_projectile(delta: float, keep_tail_at_muzzle: bool = false) -> void:
	if _impacting or _dist_left <= 0.0:
		return
	var step := minf(speed * delta, _dist_left)
	var next_pos := _cur_pos + _dir * step

	var space := get_world_3d().direct_space_state
	# Mask 1 (World/Walls) | 16 (Enemy Hurtbox Area3D) | 64 (Trees) = 81
	var ray_q := PhysicsRayQueryParameters3D.create(_cur_pos, next_pos, 81, [_shooter_rid])
	ray_q.collide_with_areas = true
	ray_q.collide_with_bodies = true
	ray_q.hit_from_inside = true
	var hit := space.intersect_ray(ray_q)

	if not hit.is_empty():
		_handle_hit(hit["position"], hit["collider"])
		return

	# Extra swept sphere check against Hurtbox layer (16) so grazing shots never tunnel or clip
	var shape_q := PhysicsShapeQueryParameters3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = 0.16
	shape_q.shape = sphere
	shape_q.transform = Transform3D(Basis.IDENTITY, next_pos)
	shape_q.collision_mask = 16
	shape_q.collide_with_areas = true
	shape_q.collide_with_bodies = false
	var area_hits := space.intersect_shape(shape_q, 1)
	if not area_hits.is_empty():
		var col: Object = area_hits[0]["collider"]
		_handle_hit(next_pos, col)
		return

	_cur_pos = next_pos
	if is_instance_valid(_muzzle_anchor) and _muzzle_anchor.is_inside_tree():
		_muzzle_pos = _muzzle_anchor.global_position
	var head_dist := maxf(INITIAL_BEAM_LEN, (_cur_pos - _muzzle_pos).dot(_dir))
	if keep_tail_at_muzzle:
		var launch_span := clampf(head_dist, INITIAL_BEAM_LEN, 1.15)
		_beam_mesh.size.z = launch_span
		global_position = _muzzle_pos + _dir * (launch_span * 0.5)
	elif head_dist <= 2.05 or _elapsed_sec <= 0.025:
		var span := clampf(head_dist, INITIAL_BEAM_LEN, 2.05)
		_beam_mesh.size.z = span
		global_position = _muzzle_pos + _dir * (span * 0.5)
	else:
		_beam_mesh.size.z = FULL_BEAM_LEN
		global_position = _muzzle_pos + _dir * (head_dist - FULL_BEAM_LEN * 0.5)
	_dist_left -= step
	if _dist_left <= 0.0:
		queue_free()


func _handle_hit(hit_pos: Vector3, collider: Object) -> void:
	global_position = hit_pos
	var hit_enemy := false
	if collider and collider.has_method("take_damage"):
		collider.take_damage(_damage, _dir, knockback_force)
		hit_enemy = true
	if not hit_enemy:
		_spawn_wall_sparks(hit_pos)
	_trigger_impact_spark()


func _spawn_wall_sparks(pos: Vector3) -> void:
	var parent_node := get_parent()
	if parent_node == null:
		return
	var p := CPUParticles3D.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1.0, 0.88, 0.48, 1.0)
	mat.emission_enabled = true
	mat.emission = Color(1.0, 0.80, 0.32, 1.0)
	mat.emission_energy_multiplier = 2.4
	var bm := BoxMesh.new()
	bm.size = Vector3(0.06, 0.06, 0.06)
	bm.material = mat
	p.mesh = bm
	p.amount = 6
	p.lifetime = 0.24
	p.one_shot = true
	p.explosiveness = 0.92
	p.direction = -_dir + Vector3(0.0, 0.45, 0.0)
	p.spread = 58.0
	p.initial_velocity_min = 2.2
	p.initial_velocity_max = 4.6
	p.gravity = Vector3(0.0, -9.0, 0.0)
	parent_node.add_child(p)
	p.global_position = pos
	p.emitting = true
	get_tree().create_timer(0.42).timeout.connect(p.queue_free)


func _trigger_impact_spark() -> void:
	if _beam:
		_beam.visible = false
	_impacting = true
	_spark_timer = 0.11

	var spark_mat := StandardMaterial3D.new()
	spark_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	spark_mat.albedo_color = Color(1.0, 0.92, 0.55, 1.0)
	spark_mat.emission_enabled = true
	spark_mat.emission = Color(1.0, 0.82, 0.32, 1.0)
	spark_mat.emission_energy_multiplier = 4.2

	var sm := SphereMesh.new()
	sm.radius = 0.13
	sm.height = 0.26
	sm.radial_segments = 8
	sm.rings = 4
	sm.material = spark_mat

	_spark = MeshInstance3D.new()
	_spark.mesh = sm
	_spark.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_spark)
