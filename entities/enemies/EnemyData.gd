class_name EnemyData
extends Resource
## Configuration resource for HD-2D enemy archetypes (Runner, Brute, etc.).

@export var id: StringName = &"runner"
@export var display_name: String = "Forest Stalker"
@export var max_hp: int = 22
@export var move_speed: float = 4.7
@export var attack_damage: int = 16
@export var attack_range: float = 1.3
@export var windup_duration: float = 0.28
@export var attack_cooldown: float = 0.85
@export var sprite_scale: float = 1.0
@export var collision_radius: float = 0.36
@export var hurtbox_radius: float = 0.78
@export var hurtbox_height: float = 1.85
@export var knockback_resistance: float = 0.0
@export var drop_chance: float = 0.28
@export var is_brute: bool = false
@export var body_tint: Color = Color.WHITE
@export var eye_hdr_color: Color = Color(3.6, 0.22, 0.22, 1.0)
@export_group("Asset Overrides (Optional)")
@export var body_texture: Texture2D
@export var eyes_texture: Texture2D
