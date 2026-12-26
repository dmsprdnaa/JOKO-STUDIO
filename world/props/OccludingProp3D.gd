extends StaticBody3D
## Tactical cover prop with per-instance material camera-occlusion fade (matches Tree3D behavior).

var _occluded: bool = false
var _fade_alpha: float = 1.0
var _target_alpha: float = 1.0
var _mats: Array[StandardMaterial3D] = []


func _ready() -> void:
	set_process(false)
	call_deferred("_cache_unique_materials")


func setup_occlusion() -> void:
	_cache_unique_materials()


func _cache_unique_materials() -> void:
	if not _mats.is_empty():
		return
	for child in get_children():
		if child is MeshInstance3D:
			var mi := child as MeshInstance3D
			var src_mat: Material = mi.material_override
			if src_mat == null and mi.mesh != null and mi.mesh.get_surface_count() > 0:
				src_mat = mi.mesh.surface_get_material(0)
			if src_mat is StandardMaterial3D:
				var uniq := src_mat.duplicate() as StandardMaterial3D
				mi.material_override = uniq
				_mats.append(uniq)


func set_occluded(occluded: bool) -> void:
	if _mats.is_empty():
		_cache_unique_materials()
	if _occluded == occluded:
		return
	_occluded = occluded
	_target_alpha = 0.28 if occluded else 1.0
	set_process(true)


func _process(delta: float) -> void:
	_fade_alpha = lerpf(_fade_alpha, _target_alpha, clampf(delta * 12.0, 0.0, 1.0))
	if absf(_fade_alpha - _target_alpha) < 0.015:
		_fade_alpha = _target_alpha
		set_process(false)

	var use_hash := _fade_alpha < 0.98
	for mat in _mats:
		if not is_instance_valid(mat):
			continue
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_HASH if use_hash else BaseMaterial3D.TRANSPARENCY_DISABLED
		mat.albedo_color.a = _fade_alpha
