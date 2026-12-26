extends Node3D
## Lightweight temporary ground stain quad spawned when an enemy is defeated, with max cap and smooth fade-out.

const MAX_ACTIVE_STAINS: int = 18

static var _shared_tex: ImageTexture

var _life: float = 7.5
var _fade_dur: float = 1.6
var _mat: StandardMaterial3D


static func _get_splat_texture() -> ImageTexture:
	if _shared_tex == null:
		var s := 24
		var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
		var rng := RandomNumberGenerator.new()
		rng.seed = 6767
		var c := Vector2(s * 0.5, s * 0.5)
		for y in range(s):
			for x in range(s):
				var d := Vector2(x, y).distance_to(c) / (s * 0.5)
				var wobble := rng.randf_range(-0.18, 0.16)
				if d + wobble < 0.78:
					var alpha := clampf((0.86 - d) * 1.15, 0.0, 0.85)
					var shade := rng.randf_range(0.8, 1.1)
					img.set_pixel(x, y, Color(0.24 * shade, 0.07 * shade, 0.09 * shade, alpha))
		_shared_tex = ImageTexture.create_from_image(img)
	return _shared_tex


func setup(world_pos: Vector3, is_brute: bool, scale_mult: float = 1.0) -> void:
	add_to_group("ground_stains")
	var existing := get_tree().get_nodes_in_group("ground_stains")
	if existing.size() > MAX_ACTIVE_STAINS:
		var oldest := existing[0]
		if oldest != self and is_instance_valid(oldest):
			oldest.queue_free()

	global_position = Vector3(world_pos.x, 0.014, world_pos.z)
	rotation.y = randf_range(0.0, TAU)
	var size := (randf_range(1.25, 1.55) if is_brute else randf_range(0.85, 1.12)) * scale_mult

	_mat = StandardMaterial3D.new()
	_mat.albedo_texture = _get_splat_texture()
	_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.roughness = 0.96
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL

	var pm := PlaneMesh.new()
	pm.size = Vector2(size, size)
	pm.material = _mat

	var mi := MeshInstance3D.new()
	mi.mesh = pm
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _process(delta: float) -> void:
	_life -= delta
	if _life <= _fade_dur and _mat:
		_mat.albedo_color.a = clampf(_life / _fade_dur, 0.0, 1.0)
	if _life <= 0.0:
		queue_free()
