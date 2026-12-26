extends Control
## Pause menu active only during gameplay (Esc), containing Resume, Settings, Restart, and Main Menu.

signal pause_requested
signal resume_requested
signal training_requested
signal restart_requested
signal main_menu_requested

var can_pause: bool = false

@onready var pause_card: PanelContainer = $Center/PauseCard
@onready var settings_panel: PanelContainer = $Center/SettingsPanel
@onready var resume_btn: Button = $Center/PauseCard/VBox/Buttons/ResumeButton
@onready var training_btn: Button = $Center/PauseCard/VBox/Buttons/TrainingButton
@onready var settings_btn: Button = $Center/PauseCard/VBox/Buttons/SettingsButton
@onready var restart_btn: Button = $Center/PauseCard/VBox/Buttons/RestartButton
@onready var menu_btn: Button = $Center/PauseCard/VBox/Buttons/MenuButton


func _ready() -> void:
	visible = false
	resume_btn.pressed.connect(func() -> void: resume_requested.emit())
	training_btn.pressed.connect(func() -> void: training_requested.emit())
	settings_btn.pressed.connect(_open_settings)
	restart_btn.pressed.connect(func() -> void: restart_requested.emit())
	menu_btn.pressed.connect(func() -> void: main_menu_requested.emit())
	settings_panel.back_pressed.connect(_show_pause_card)


func set_training_mode(is_training: bool) -> void:
	if training_btn:
		training_btn.text = "MODE NORMAL" if is_training else "MODE TRAINING"


func open_pause() -> void:
	visible = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_show_pause_card()


func close_pause() -> void:
	visible = false
	settings_panel.visible = false
	pause_card.visible = true


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_ESCAPE:
		if visible:
			if settings_panel.visible:
				_show_pause_card()
			else:
				resume_requested.emit()
			get_viewport().set_input_as_handled()
		elif can_pause:
			pause_requested.emit()
			get_viewport().set_input_as_handled()


func _show_pause_card() -> void:
	pause_card.visible = true
	settings_panel.visible = false
	resume_btn.grab_focus()


func _open_settings() -> void:
	pause_card.visible = false
	settings_panel.refresh_from_settings()
	settings_panel.visible = true
	settings_panel.focus_default()
