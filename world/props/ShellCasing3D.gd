extends Node3D
## Lightweight ejected brass shell casing with single analytic ground bounce, ting SFX, and capped pool cleanup.

const MAX_ACTIVE_CASINGS: int = 16

static var _shared_mesh: BoxMesh

var _vel: Vector3 = Vector3.ZERO
var _rot_vel: Vector3 = Vector3.ZERO
var _bounced: bool = false
var _resting: bool = false
var _rest_timer: float = 2.2

var _mesh_inst: MeshInstance3D


static func _get_mesh() -> BoxMesh:
	if _shared_mesh == null:
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.92, 0.72, 0.26, 1.0)
		mat.metallic = 0.75
		mat.roughness = 0.35
		_shared_mesh = BoxMesh.new()
		_shared_mesh.size = Vector3(0.06, 0.026, 0.026)
		_shared_mesh.material = mat
	return _shared_mesh


func _ready() -> void:
	add_to_group("shell_casings")
	var existing := get_tree().get_nodes_in_group("shell_casings")
	if existing.size() > MAX_ACTIVE_CASINGS:
		var oldest := existing[0]
		if oldest != self and is_instance_valid(oldest):
			oldest.queue_free()

	_mesh_inst = MeshInstance3D.new()
	_mesh_inst.mesh = _get_mesh()
	_mesh_inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_mesh_inst)


func eject(start_pos: Vector3, right_dir: Vector3) -> void:
	global_position = start_pos
	var flat_r := Vector3(right_dir.x, 0.0, right_dir.z).normalized()
	if flat_r.length_squared() < 0.001:
		flat_r = Vector3.RIGHT
	_vel = flat_r * randf_range(2.2, 3.3) + Vector3(randf_range(-0.6, 0.6), randf_range(2.5, 3.4), randf_range(-0.6, 0.6))
	_rot_vel = Vector3(randf_range(-14.0, 14.0), randf_range(-16.0, 16.0), randf_range(-18.0, 18.0))


func _process(delta: float) -> void:
	if not _resting:
		_vel.y -= 15.5 * delta
		global_position += _vel * delta
		_mesh_inst.rotation += _rot_vel * delta

		if global_position.y <= 0.02:
			global_position.y = 0.02
			if not _bounced:
				_bounced = true
				_vel.y = absf(_vel.y) * 0.36
				_vel.x *= 0.45
				_vel.z *= 0.45
				_rot_vel *= 0.45
				AudioManager.play_sfx(&"shell_ting", -9.0)
			else:
				_resting = true
				_vel = Vector3.ZERO
				_mesh_inst.rotation.x = 0.0
				_mesh_inst.rotation.z = 0.0
	else:
		_rest_timer -= delta
		if _rest_timer <= 0.4:
			var s := clampf(_rest_timer / 0.4, 0.0, 1.0)
			scale = Vector3.ONE * s
		if _rest_timer <= 0.0:
			queue_free()
