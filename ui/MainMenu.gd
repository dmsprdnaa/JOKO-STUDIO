extends Control
## Main Menu overlaid on the live 3D arena with Start, Controls, Settings, and Quit.

signal start_requested
signal training_requested
signal quit_requested

@onready var menu_card: PanelContainer = $Center/MenuCard
@onready var controls_panel: PanelContainer = $Center/ControlsPanel
@onready var settings_panel: PanelContainer = $Center/SettingsPanel
@onready var start_btn: Button = $Center/MenuCard/VBox/Buttons/StartButton
@onready var training_btn: Button = $Center/MenuCard/VBox/Buttons/TrainingButton
@onready var controls_btn: Button = $Center/MenuCard/VBox/Buttons/ControlsButton
@onready var settings_btn: Button = $Center/MenuCard/VBox/Buttons/SettingsButton
@onready var quit_btn: Button = $Center/MenuCard/VBox/Buttons/QuitButton


func _ready() -> void:
	start_btn.pressed.connect(func() -> void: start_requested.emit())
	training_btn.pressed.connect(func() -> void: training_requested.emit())
	controls_btn.pressed.connect(_open_controls)
	settings_btn.pressed.connect(_open_settings)
	quit_btn.pressed.connect(func() -> void: quit_requested.emit())
	controls_panel.back_pressed.connect(_show_root_card)
	settings_panel.back_pressed.connect(_show_root_card)
	_show_root_card()


func open_menu() -> void:
	visible = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_show_root_card()


func _unhandled_input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_ESCAPE:
		if controls_panel.visible or settings_panel.visible:
			_show_root_card()
			get_viewport().set_input_as_handled()


func _show_root_card() -> void:
	menu_card.visible = true
	controls_panel.visible = false
	settings_panel.visible = false
	start_btn.grab_focus()


func _open_controls() -> void:
	menu_card.visible = false
	settings_panel.visible = false
	controls_panel.visible = true
	controls_panel.focus_default()


func _open_settings() -> void:
	menu_card.visible = false
	controls_panel.visible = false
	settings_panel.refresh_from_settings()
	settings_panel.visible = true
	settings_panel.focus_default()
