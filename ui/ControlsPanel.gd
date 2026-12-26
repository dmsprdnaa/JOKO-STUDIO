extends PanelContainer
## Controls summary panel in Bahasa Indonesia.

signal back_pressed

@onready var back_btn: Button = $VBox/BackButton


func _ready() -> void:
	back_btn.pressed.connect(func() -> void: back_pressed.emit())


func focus_default() -> void:
	back_btn.grab_focus()
