class_name EnemyHitbox
extends Area3D
## Modular 3D hurtbox collider for EnemyBase16 supporting separate Head (crit) and Body multipliers.

@export var is_head: bool = false
@export var damage_multiplier: float = 1.0

var owner_enemy: Node = null


func take_damage(amount: int, hit_dir: Vector3 = Vector3.ZERO, knockback_force: float = 0.0) -> void:
	if owner_enemy and is_instance_valid(owner_enemy) and owner_enemy.has_method("receive_hitbox_damage"):
		owner_enemy.receive_hitbox_damage(amount, hit_dir, knockback_force, is_head, damage_multiplier, global_position)
