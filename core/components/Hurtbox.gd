class_name Hurtbox
extends Area3D
## Dedicated bullet hurtbox forwarding damage and knockback to parent entity.

@export var target_node_path: NodePath = NodePath("..")

@onready var _target: Node = get_node_or_null(target_node_path)


func take_damage(amount: int, knockback_dir: Vector3 = Vector3.ZERO, knockback_force: float = 6.5) -> void:
	if _target and _target.has_method("take_damage"):
		_target.take_damage(amount, knockback_dir, knockback_force)
