extends StaticBody3D
## HD-2D tree built from a slender bark-textured trunk, multi-clustered leaf cards, and smooth camera occlusion dither fade.

@export var trunk_height: float = 2.6
@export var canopy_scale: float = 1.0
@export var trunk_radius_scale: float = 1.0

var _bark_mat: StandardMaterial3D
var _leaf_mat: StandardMaterial3D
var _occluded: bool = false
var _fade_alpha: float = 1.0
var _target_alpha: float = 1.0


func _ready() -> void:
	set_process(false)


func setup(bark_tex: Texture2D, leaf_tex: Texture2D, rng_seed: int) -> void:
	add_to_group("tall_occluders")
	collision_layer = 64
	collision_mask = 0

	_bark_mat = StandardMaterial3D.new()
	_bark_mat.albedo_texture = bark_tex
	_bark_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	_bark_mat.uv1_scale = Vector3(2.0, maxf(2.0, trunk_height * 0.75), 1.0)
	_bark_mat.roughness = 0.94

	# Prevent edge bleeding and harsh black self-shadow lines between intersecting leaf cards
	_leaf_mat = StandardMaterial3D.new()
	_leaf_mat.albedo_texture = leaf_tex
	_leaf_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	_leaf_mat.texture_repeat = false
	_leaf_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	_leaf_mat.alpha_scissor_threshold = 0.5
	_leaf_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_leaf_mat.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP
	_leaf_mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	_leaf_mat.disable_receive_shadows = true
	_leaf_mat.roughness = 0.92

	var r_top := 0.22 * trunk_radius_scale
	var r_bot := 0.34 * trunk_radius_scale

	var trunk_mesh := CylinderMesh.new()
	trunk_mesh.top_radius = r_top
	trunk_mesh.bottom_radius = r_bot
	trunk_mesh.height = trunk_height
	trunk_mesh.radial_segments = 10
	trunk_mesh.material = _bark_mat

	var trunk_mi := MeshInstance3D.new()
	trunk_mi.mesh = trunk_mesh
	trunk_mi.position = Vector3(0.0, trunk_height * 0.5, 0.0)
	add_child(trunk_mi)

	var col_shape := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = r_bot
	cyl.height = trunk_height
	col_shape.shape = cyl
	col_shape.position = Vector3(0.0, trunk_height * 0.5, 0.0)
	add_child(col_shape)

	# Build a QuadMesh with upward-biased normals for uniform soft foliage shading
	var card_mesh := _build_soft_leaf_quad(2.05 * canopy_scale, 1.85 * canopy_scale)
	card_mesh.surface_set_material(0, _leaf_mat)

	var rng := RandomNumberGenerator.new()
	rng.seed = rng_seed
	var cluster_configs := [
		# Relative offsets above trunk_height
		[Vector3(-0.68, 0.05, 0.35), Vector3(-24.0, -32.0, 14.0), 0.92],
		[Vector3(0.68, 0.08, 0.30), Vector3(-22.0, 34.0, -14.0), 0.92],
		[Vector3(0.0, 0.12, -0.62), Vector3(-36.0, 8.0, 0.0), 0.95],
		[Vector3(-0.52, 0.22, -0.42), Vector3(-30.0, -68.0, 8.0), 0.88],
		[Vector3(0.55, 0.20, -0.40), Vector3(-30.0, 68.0, -8.0), 0.88],
		[Vector3(-0.28, 0.45, 0.48), Vector3(-18.0, -14.0, 6.0), 0.96],
		[Vector3(0.30, 0.48, 0.45), Vector3(-18.0, 16.0, -6.0), 0.96],
		[Vector3(0.0, 0.88, 0.05), Vector3(-34.0, 4.0, 0.0), 1.05],
		[Vector3(0.0, 0.95, -0.15), Vector3(-52.0, 82.0, 0.0), 0.95],
	]

	for cfg in cluster_configs:
		var leaf_mi := MeshInstance3D.new()
		leaf_mi.mesh = card_mesh
		var off: Vector3 = cfg[0]
		leaf_mi.position = Vector3(off.x * canopy_scale, trunk_height + off.y * canopy_scale, off.z * canopy_scale)
		var rot: Vector3 = cfg[1]
		rot.y += rng.randf_range(-12.0, 12.0)
		rot.x += rng.randf_range(-6.0, 6.0)
		leaf_mi.rotation_degrees = rot
		var s: float = float(cfg[2]) * rng.randf_range(0.94, 1.06)
		leaf_mi.scale = Vector3(s, s, s)
		leaf_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED
		add_child(leaf_mi)

	# Dedicated canopy occlusion trigger (layer 128) so camera sightline raycasts fade leafy crowns too
	var canopy_occ := Area3D.new()
	canopy_occ.collision_layer = 128
	canopy_occ.collision_mask = 0
	canopy_occ.monitoring = false
	canopy_occ.monitorable = true
	var occ_shape := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 1.65 * canopy_scale
	occ_shape.shape = sph
	occ_shape.position = Vector3(0.0, trunk_height + 0.35 * canopy_scale, 0.0)
	canopy_occ.add_child(occ_shape)
	add_child(canopy_occ)


func get_canopy_world_pos() -> Vector3:
	return global_position + Vector3(0.0, trunk_height + 0.35 * canopy_scale, 0.0)


func get_canopy_radius() -> float:
	return 2.05 * canopy_scale


func set_occluded(occluded: bool) -> void:
	if _occluded == occluded:
		return
	_occluded = occluded
	_target_alpha = 0.08 if occluded else 1.0
	set_process(true)


func _process(delta: float) -> void:
	_fade_alpha = lerpf(_fade_alpha, _target_alpha, clampf(delta * 10.0, 0.0, 1.0))
	if absf(_fade_alpha - _target_alpha) < 0.015:
		_fade_alpha = _target_alpha
		set_process(false)

	if _bark_mat == null or _leaf_mat == null:
		return

	if _fade_alpha < 0.98:
		_bark_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_HASH
		_leaf_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_HASH
		_bark_mat.albedo_color.a = _fade_alpha
		_leaf_mat.albedo_color.a = _fade_alpha
	else:
		_bark_mat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
		_leaf_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		_bark_mat.albedo_color.a = 1.0
		_leaf_mat.albedo_color.a = 1.0


func _build_soft_leaf_quad(w: float, h: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hw := w * 0.5
	var hh := h * 0.5
	var n := Vector3(0.0, 0.88, 0.47).normalized()

	var tl := Vector3(-hw, hh, 0.0)
	var tr := Vector3(hw, hh, 0.0)
	var br := Vector3(hw, -hh, 0.0)
	var bl := Vector3(-hw, -hh, 0.0)

	st.set_normal(n)
	st.set_uv(Vector2(0.0, 0.0))
	st.add_vertex(tl)
	st.set_normal(n)
	st.set_uv(Vector2(1.0, 0.0))
	st.add_vertex(tr)
	st.set_normal(n)
	st.set_uv(Vector2(1.0, 1.0))
	st.add_vertex(br)

	st.set_normal(n)
	st.set_uv(Vector2(0.0, 0.0))
	st.add_vertex(tl)
	st.set_normal(n)
	st.set_uv(Vector2(1.0, 1.0))
	st.add_vertex(br)
	st.set_normal(n)
	st.set_uv(Vector2(0.0, 1.0))
	st.add_vertex(bl)

	return st.commit()
