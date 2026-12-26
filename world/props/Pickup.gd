extends Area3D
## Floating pixel-art Ammo Crate or Medkit pickup with soft night-visible glow.

enum PickupType { AMMO, MEDKIT }

const AMMO_TEX: Texture2D = preload("res://assets/sprites/pickups/pickup_ammo.png")
const MEDKIT_TEX: Texture2D = preload("res://assets/sprites/pickups/pickup_medkit.png")

@export var pickup_type: PickupType = PickupType.AMMO
@export var ammo_amount: int = 8
@export var heal_amount: int = 35
@export_group("Asset Overrides (Optional)")
@export var ammo_texture_override: Texture2D
@export var medkit_texture_override: Texture2D

var _t: float = 0.0
var _collected: bool = false

@onready var sprite: Sprite3D = $Sprite3D
@onready var glow_light: OmniLight3D = $GlowLight


func _ready() -> void:
	add_to_group("pickups")
	_apply_visuals()
	body_entered.connect(_on_body_entered)


func setup(p_type: int) -> void:
	pickup_type = p_type as PickupType
	if is_node_ready():
		_apply_visuals()


func _apply_visuals() -> void:
	sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	if pickup_type == PickupType.AMMO:
		sprite.texture = ammo_texture_override if ammo_texture_override != null else AMMO_TEX
		sprite.modulate = Color(0.95, 0.92, 0.84, 1.0)
		glow_light.light_color = Color(0.98, 0.82, 0.36, 1.0)
	else:
		sprite.texture = medkit_texture_override if medkit_texture_override != null else MEDKIT_TEX
		sprite.modulate = Color(0.86, 0.90, 0.88, 1.0)
		glow_light.light_color = Color(0.36, 0.92, 0.52, 1.0)
	if sprite.texture != null and sprite.texture.get_height() > 0:
		sprite.pixel_size = 0.56 / float(sprite.texture.get_height())


func _process(delta: float) -> void:
	_t += delta
	sprite.position.y = 0.28 + sin(_t * 3.4) * 0.055
	glow_light.light_energy = 0.36 + sin(_t * 4.0) * 0.09


func _on_body_entered(body: Node3D) -> void:
	if _collected or not body.is_in_group("player"):
		return
	if pickup_type == PickupType.AMMO:
		if body.has_method("add_ammo") and body.add_ammo(ammo_amount):
			_collected = true
			AudioManager.play_sfx(&"pickup_ammo", -3.0)
			queue_free()
	else:
		if body.has_method("heal_hp") and body.heal_hp(heal_amount) > 0:
			_collected = true
			AudioManager.play_sfx(&"pickup_medkit", -2.5, false)
			queue_free()
