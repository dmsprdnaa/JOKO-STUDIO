class_name EnemyProfile
extends Resource
## Generic data-driven profile for modular 16-DIR enemies (BIPED or QUADRUPED).

enum StanceMode {
	BIPED = 0,
	QUADRUPED = 1,
}

@export_group("Identity & Visuals")
@export var enemy_name: String = "Enemy16"
@export var stance_mode: StanceMode = StanceMode.QUADRUPED
@export_dir var parts_folder: String = "res://assets/sprites/enemies/spine_brute/parts_16dir"
@export_file("*.json") var rig_meta_path: String = "res://assets/sprites/enemies/spine_brute/parts_16dir/rig_sockets_16dir.json"
@export var visual_scale: float = 1.06
@export var head_scale: float = 0.64
@export var head_glow_eyes: bool = true
@export var tint_color: Color = Color.WHITE
@export var has_pelvis_part: bool = false
@export var headshot_multiplier: float = 2.0
@export var body_radius: float = 0.92
@export var body_height: float = 1.95
@export var attack_stop_distance: float = 1.95
@export var hitbox_body_radius: float = 0.56
@export var hitbox_body_length: float = 1.65
@export var hitbox_head_radius: float = 0.32
@export var death_stain_scale: float = 1.55

@export_group("Vitals & Movement")
@export var max_hp: int = 280
@export var move_speed: float = 4.45
@export var patrol_speed: float = 1.35
@export var detection_radius: float = 12.5
@export var lose_interest_radius: float = 18.0
@export var stagger_duration: float = 0.35
@export var stagger_headshots_required: int = 2

@export_group("Close Ground Slam (Action 1)")
@export var slam_damage: int = 24
@export var slam_range: float = 2.60
@export var slam_radius: float = 2.25
@export var slam_windup: float = 0.38
@export var slam_duration: float = 0.12
@export var slam_recovery: float = 0.35
@export var slam_cooldown: float = 1.80

@export_group("Leaping Pounce Slam (Action 2)")
@export var pounce_damage: int = 30
@export var pounce_min_range: float = 3.80
@export var pounce_max_range: float = 7.50
@export var pounce_aoe_radius: float = 2.75
@export var pounce_coil_time: float = 0.25
@export var pounce_air_time: float = 0.35
@export var pounce_crash_time: float = 0.15
@export var pounce_recovery_time: float = 0.40
@export var pounce_cooldown: float = 4.50
