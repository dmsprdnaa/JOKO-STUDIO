class_name HealthComponent
extends Node
## Reusable health component for player and enemies.

signal health_changed(current_hp: int, max_hp: int)
signal damaged(amount: int)
signal healed(amount: int)
signal died

@export var max_health: int = 100

var current_health: int = 100
var _is_dead: bool = false


func _ready() -> void:
	current_health = maxi(1, max_health)
	_is_dead = false


func setup(new_max_hp: int) -> void:
	max_health = maxi(1, new_max_hp)
	current_health = max_health
	_is_dead = false
	health_changed.emit(current_health, max_health)


func take_damage(amount: int) -> bool:
	if _is_dead or amount <= 0:
		return false
	current_health = maxi(0, current_health - amount)
	damaged.emit(amount)
	health_changed.emit(current_health, max_health)
	if current_health <= 0:
		_is_dead = true
		died.emit()
	return true


func heal(amount: int) -> int:
	if _is_dead or amount <= 0 or current_health >= max_health:
		return 0
	var before := current_health
	current_health = mini(max_health, current_health + amount)
	var gained := current_health - before
	if gained > 0:
		healed.emit(gained)
		health_changed.emit(current_health, max_health)
	return gained


func is_alive() -> bool:
	return not _is_dead and current_health > 0
