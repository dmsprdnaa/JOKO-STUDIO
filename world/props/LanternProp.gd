extends Node3D
## Forest lantern prop with dark wrought-iron frame, HDR amber glass core, and gentle flickering OmniLight3D.

@export var base_light_energy: float = 2.6
@export var base_emission_energy: float = 2.4

var _t: float = 0.0
var _glass_mat: StandardMaterial3D

@onready var glass_mesh: MeshInstance3D = $GlassCore
@onready var omni_light: OmniLight3D = $OmniLight3D


func _ready() -> void:
	_glass_mat = glass_mesh.get_surface_override_material(0) as StandardMaterial3D
	if _glass_mat == null and glass_mesh.mesh:
		var base_m := glass_mesh.mesh.surface_get_material(0) as StandardMaterial3D
		if base_m:
			_glass_mat = base_m.duplicate() as StandardMaterial3D
			glass_mesh.set_surface_override_material(0, _glass_mat)


func _process(delta: float) -> void:
	_t += delta
	var flicker := 1.0 + sin(_t * 7.2) * 0.06 + sin(_t * 17.5) * 0.035
	omni_light.light_energy = base_light_energy * flicker
	if _glass_mat:
		_glass_mat.emission_energy_multiplier = base_emission_energy * flicker
