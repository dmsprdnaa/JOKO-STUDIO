class_name WaveData
extends Resource
## Wave configuration resource defining atmosphere preset and enemy composition.

@export var wave_number: int = 1
@export var wave_title: String = "Gelombang 1"
@export var atmosphere_preset: int = 0 # 0: Sore Cerah, 1: Berkabut, 2: Malam
@export var runner_count: int = 5
@export var brute_count: int = 0
@export var spawn_interval: float = 1.4
@export var max_concurrent: int = 5
