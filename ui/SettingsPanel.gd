extends PanelContainer
## Reusable Audio & Display settings panel shared by MainMenu and PauseMenu.

signal back_pressed

@onready var master_slider: HSlider = $VBox/MasterRow/MasterSlider
@onready var master_val: Label = $VBox/MasterRow/MasterValue
@onready var sfx_slider: HSlider = $VBox/SFXRow/SFXSlider
@onready var sfx_val: Label = $VBox/SFXRow/SFXValue
@onready var amb_slider: HSlider = $VBox/AmbienceRow/AmbienceSlider
@onready var amb_val: Label = $VBox/AmbienceRow/AmbienceValue
@onready var fullscreen_check: CheckButton = $VBox/DisplayRow/FullscreenToggle
@onready var touch_option: OptionButton = $VBox/TouchRow/TouchOption
@onready var back_btn: Button = $VBox/BackButton

var _syncing: bool = false


func _ready() -> void:
	master_slider.value_changed.connect(_on_master_changed)
	sfx_slider.value_changed.connect(_on_sfx_changed)
	amb_slider.value_changed.connect(_on_ambience_changed)
	fullscreen_check.toggled.connect(_on_fullscreen_toggled)
	touch_option.item_selected.connect(_on_touch_mode_selected)
	back_btn.pressed.connect(func() -> void: back_pressed.emit())
	refresh_from_settings()


func refresh_from_settings() -> void:
	_syncing = true
	var m_pct := roundf(SettingsManager.master_volume * 100.0)
	var s_pct := roundf(SettingsManager.sfx_volume * 100.0)
	var a_pct := roundf(SettingsManager.ambience_volume * 100.0)
	master_slider.value = m_pct
	sfx_slider.value = s_pct
	amb_slider.value = a_pct
	master_val.text = "%d%%" % int(m_pct)
	sfx_val.text = "%d%%" % int(s_pct)
	amb_val.text = "%d%%" % int(a_pct)
	fullscreen_check.button_pressed = SettingsManager.fullscreen
	touch_option.selected = SettingsManager.touch_control_mode
	_syncing = false


func focus_default() -> void:
	master_slider.grab_focus()


func _on_master_changed(val: float) -> void:
	master_val.text = "%d%%" % int(roundf(val))
	if _syncing:
		return
	SettingsManager.set_master_volume(val / 100.0)


func _on_sfx_changed(val: float) -> void:
	sfx_val.text = "%d%%" % int(roundf(val))
	if _syncing:
		return
	SettingsManager.set_sfx_volume(val / 100.0)


func _on_ambience_changed(val: float) -> void:
	amb_val.text = "%d%%" % int(roundf(val))
	if _syncing:
		return
	SettingsManager.set_ambience_volume(val / 100.0)


func _on_fullscreen_toggled(pressed: bool) -> void:
	if _syncing:
		return
	SettingsManager.set_fullscreen(pressed)


func _on_touch_mode_selected(idx: int) -> void:
	if _syncing:
		return
	SettingsManager.set_touch_control_mode(idx)
