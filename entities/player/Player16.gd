extends "res://entities/player/Player.gd"
class_name Player16
## HD-2D 16-Direction Player Rig (EthrA upgrade):
## 9-angle modular Head/Torso/Backpack + 16-sector narrow hysteresis (+-4.5 deg),
## aim_visual_angle sweep interpolation, Head Lead (+-22.5 deg), Turn-in-place step,
## and toggleable 14 FPS stepped animation vs 60 FPS.

const TEX_HEAD_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/head_9_sheet.png")
const TEX_TORSO_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/torso_9_sheet.png")
const TEX_BACKPACK_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/backpack_9_sheet.png")
const TEX_PELVIS_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/pelvis_9_sheet.png")
const TEX_BOOT_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/boot_only_9_sheet.png")
const TEX_BOOT_FAR_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/boot_only_far_9_sheet.png")
const TEX_WEAPON_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/weapon_9_sheet.png")
const TEX_UPPER_ARM_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/upper_arm_9_sheet.png")
const TEX_UPPER_ARM_FAR_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/upper_arm_far_9_sheet.png")
const TEX_FOREARM_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/forearm_9_sheet.png")
const TEX_FOREARM_FAR_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/forearm_far_9_sheet.png")
const TEX_THIGH_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/thigh_9_sheet.png")
const TEX_THIGH_FAR_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/thigh_far_9_sheet.png")
const TEX_SHIN_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/shin_only_9_sheet.png")
const TEX_SHIN_FAR_16: Texture2D = preload("res://assets/sprites/player/parts_16dir/shin_only_far_9_sheet.png")
const RIG_META_16_PATH: String = "res://assets/sprites/player/parts_16dir/player_rig_meta.json"

@export_group("16-Dir Movement Feel")
@export var visual_sweep_deg_per_sec: float = 1260.0 # ~60 deg sweep in ~0.048s so in-between frames show
@export var sector_hysteresis_deg: float = 4.0
@export var head_lead_weight: float = 0.52
@export var head_lead_max_deg: float = 22.5
@export var turn_step_threshold_deg: float = 46.0
@export var stepped_anim_enabled: bool = false
@export var stepped_anim_fps: float = 14.0

var rig_meta_16: Dictionary = {}
var _visual_facing_xz: Vector2 = Vector2.DOWN
var _head_facing_xz: Vector2 = Vector2.DOWN
var _prev_turn_facing_xz: Vector2 = Vector2.DOWN
var _accumulated_yaw_rad: float = 0.0
var _turn_step_timer: float = 0.0
var _turn_step_phase: float = 0.0
var _turn_step_alt: float = 1.0
var _anim_step_accum: float = 0.0
var _anim_step_ready_delta: float = 0.0

var _torso_row_9: int = 0
var _torso_flip_9: bool = false
var _head_row_9: int = 0
var _head_flip_9: bool = false


func _is_16dir_rig() -> bool:
	return true


func _configure_head_torso_pack_hooks() -> void:
	torso_sprite.texture = TEX_TORSO_16
	backpack_sprite.texture = TEX_BACKPACK_16
	head_sprite.texture = TEX_HEAD_16
	pelvis_sprite.texture = TEX_PELVIS_16
	boot_l_sprite.texture = TEX_BOOT_16
	boot_r_sprite.texture = TEX_BOOT_16
	weapon_sprite.texture = TEX_WEAPON_16
	upper_arm_l_sprite.texture = TEX_UPPER_ARM_16
	upper_arm_r_sprite.texture = TEX_UPPER_ARM_16
	forearm_l_sprite.texture = TEX_FOREARM_16
	forearm_r_sprite.texture = TEX_FOREARM_16
	thigh_l_sprite.texture = TEX_THIGH_16
	thigh_r_sprite.texture = TEX_THIGH_16
	shin_l_sprite.texture = TEX_SHIN_16
	shin_r_sprite.texture = TEX_SHIN_16
	_load_rig_meta_16()


func _load_rig_meta_16() -> void:
	if not rig_meta_16.is_empty():
		return
	if FileAccess.file_exists(RIG_META_16_PATH):
		var f := FileAccess.open(RIG_META_16_PATH, FileAccess.READ)
		if f:
			var parsed: Variant = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				rig_meta_16 = parsed


func toggle_stepped_anim() -> bool:
	stepped_anim_enabled = not stepped_anim_enabled
	_anim_step_accum = 0.0
	return stepped_anim_enabled


func reset_for_menu() -> void:
	super.reset_for_menu()
	_reset_16dir_feel_state()


func reset_for_gameplay() -> void:
	super.reset_for_gameplay()
	_reset_16dir_feel_state()


func _reset_16dir_feel_state() -> void:
	_visual_facing_xz = _body_facing_xz
	_head_facing_xz = _body_facing_xz
	_prev_turn_facing_xz = _body_facing_xz
	_accumulated_yaw_rad = 0.0
	_turn_step_timer = 0.0
	_turn_step_phase = 0.0
	_turn_step_alt = 1.0
	_anim_step_accum = 0.0
	_anim_step_ready_delta = 0.0
	_torso_row_9 = 0
	_torso_flip_9 = false
	_head_row_9 = 0
	_head_flip_9 = false


func _get_visual_facing_xz() -> Vector2:
	return _visual_facing_xz


func _step_rig_extension(delta: float, wants_move: bool) -> void:
	# 1) Stepped Animation discrete clock accumulator (keeps motion/aim/camera at 60 FPS)
	if stepped_anim_enabled:
		var step_interval := 1.0 / maxf(stepped_anim_fps, 1.0)
		_anim_step_accum += delta
		if _anim_step_accum >= step_interval:
			var ticks := floorf(_anim_step_accum / step_interval)
			_anim_step_ready_delta = ticks * step_interval
			_anim_step_accum -= _anim_step_ready_delta
		else:
			_anim_step_ready_delta = 0.0
	else:
		_anim_step_ready_delta = delta

	# 2) aim_visual_angle sweep toward target facing (allows in-between sectors on rapid flicks)
	var target_vis := _body_facing_xz.normalized()
	if _is_climbing and _climb_dir.length_squared() > 0.001:
		target_vis = Vector2(_climb_dir.x, _climb_dir.z).normalized()
	elif _dodge_timer > 0.0 and _dodge_dir.length_squared() > 0.001:
		target_vis = Vector2(_dodge_dir.x, _dodge_dir.z).normalized()
	if target_vis.length_squared() < 0.0001:
		target_vis = Vector2.DOWN
	if _visual_facing_xz.length_squared() < 0.0001:
		_visual_facing_xz = target_vis

	if auto_turntable_enabled or _dodge_timer > 0.0 or _is_climbing:
		_visual_facing_xz = target_vis
	else:
		var ang_err := _visual_facing_xz.angle_to(target_vis)
		var max_step := deg_to_rad(visual_sweep_deg_per_sec) * delta
		if absf(ang_err) <= max_step or absf(ang_err) < 0.01:
			_visual_facing_xz = target_vis
		else:
			_visual_facing_xz = _visual_facing_xz.rotated(signf(ang_err) * max_step).normalized()

	# 3) Smooth Head Lead (~0.5x toward target look, clamped strictly +-22.5 deg of torso)
	var lead_target := _aim_dir_xz if ((aim_weight > 0.15 or _combat_aim_lock_timer > 0.0 or auto_turntable_enabled) and not _is_climbing) else target_vis
	if lead_target.length_squared() < 0.0001:
		lead_target = target_vis
	var diff_to_lead := _visual_facing_xz.angle_to(lead_target)
	var max_lead := deg_to_rad(head_lead_max_deg)
	var desired_lead := clampf(diff_to_lead * head_lead_weight, -max_lead, max_lead)
	var goal_head := _visual_facing_xz.rotated(desired_lead).normalized()
	if _head_facing_xz.length_squared() < 0.0001:
		_head_facing_xz = goal_head
	_head_facing_xz = _slerp_vec2(_head_facing_xz, goal_head, clampf(delta * 26.0, 0.0, 1.0))

	# 4) Turn-in-place step when Idle using accumulated yaw delta (~46 deg per alternating step)
	var h_speed := Vector2(velocity.x, velocity.z).length()
	if h_speed > 0.35 or wants_move or _dodge_timer > 0.0 or _is_climbing:
		_prev_turn_facing_xz = _visual_facing_xz
		_accumulated_yaw_rad = 0.0
		_turn_step_timer = 0.0
		_turn_step_phase = 0.0
	else:
		if _turn_step_timer > 0.0:
			_turn_step_timer = maxf(0.0, _turn_step_timer - delta)
			var step_dt := _anim_step_ready_delta if stepped_anim_enabled else delta
			_turn_step_phase = clampf(_turn_step_phase + step_dt / 0.26, 0.0, 1.0)
		var dyaw := absf(_prev_turn_facing_xz.angle_to(_visual_facing_xz))
		_prev_turn_facing_xz = _visual_facing_xz
		_accumulated_yaw_rad += dyaw
		var thresh_rad := deg_to_rad(turn_step_threshold_deg)
		if _accumulated_yaw_rad >= thresh_rad and _turn_step_timer <= 0.0:
			_turn_step_timer = 0.26
			_turn_step_phase = 0.0
			_turn_step_alt = -_turn_step_alt
			_accumulated_yaw_rad = fmod(_accumulated_yaw_rad, maxf(thresh_rad, 0.05))
			if is_on_floor() and not auto_turntable_enabled:
				AudioManager.play_sfx(&"footstep", -11.5)


func _get_anim_delta_for_visual(delta: float) -> float:
	if stepped_anim_enabled:
		return _anim_step_ready_delta
	return delta


func _get_turn_in_place_step() -> Dictionary:
	if _turn_step_timer > 0.0:
		return {"active": true, "phase": _turn_step_phase, "alt": _turn_step_alt}
	return {}


func _quantize_dir_to_9(dir_xz: Vector2, cam_fwd: Vector3, cam_right: Vector3, prev_row: int, prev_flip: bool, hyst_deg: float, snap: bool) -> Dictionary:
	var dir_3d := Vector3(dir_xz.x, 0.0, dir_xz.y).normalized()
	if dir_3d.length_squared() < 0.0001:
		dir_3d = Vector3.BACK
	var fwd_dot := dir_3d.dot(cam_fwd)
	var side_dot := dir_3d.dot(cam_right)
	var ang := rad_to_deg(atan2(absf(side_dot), -fwd_dot))
	var cand := clampi(int(round(ang / 22.5)), 0, 8)
	var row := prev_row
	if snap:
		row = cand
	elif cand != prev_row:
		var center := float(prev_row) * 22.5
		if absf(ang - center) > (11.25 + hyst_deg):
			row = cand

	var flip := prev_flip
	if row > 0 and row < 8:
		if snap:
			flip = side_dot < 0.0
		elif prev_flip and side_dot > 0.06:
			flip = false
		elif not prev_flip and side_dot < -0.06:
			flip = true
	else:
		flip = false
	return {"row": row, "flip": flip, "ang": ang}


func _update_aim_and_facing(instant_snap: bool = false) -> void:
	super._update_aim_and_facing(instant_snap)
	if instant_snap:
		_visual_facing_xz = _body_facing_xz
		_head_facing_xz = _body_facing_xz
		_prev_turn_facing_xz = _body_facing_xz
		_accumulated_yaw_rad = 0.0

	var cam_basis := camera_rig.global_transform.basis
	var cam_fwd := Vector3(-cam_basis.z.x, 0.0, -cam_basis.z.z).normalized()
	var cam_right := Vector3(cam_basis.x.x, 0.0, cam_basis.x.z).normalized()

	var t_q := _quantize_dir_to_9(_visual_facing_xz, cam_fwd, cam_right, _torso_row_9, _torso_flip_9, sector_hysteresis_deg, instant_snap)
	_torso_row_9 = t_q["row"]
	_torso_flip_9 = t_q["flip"]

	var h_q := _quantize_dir_to_9(_head_facing_xz, cam_fwd, cam_right, _head_row_9, _head_flip_9, sector_hysteresis_deg, instant_snap)
	_head_row_9 = h_q["row"]
	_head_flip_9 = h_q["flip"]

	# Also sync 5-angle limb row smoothly with narrow hysteresis matching 16-dir sectors
	const LIMB_MAP_5: Array[int] = [0, 1, 1, 2, 2, 2, 3, 3, 4]
	_facing_row = LIMB_MAP_5[_torso_row_9]
	_facing_flip = _torso_flip_9 if (_facing_row > 0 and _facing_row < 4) else false


func _get_continuous_ang_info() -> Dictionary:
	var cam_fwd := camera_rig.get_horizontal_forward() if is_instance_valid(camera_rig) else Vector3.FORWARD
	var cam_right := camera_rig.get_horizontal_right() if is_instance_valid(camera_rig) else Vector3.RIGHT
	var vis := _get_visual_facing_xz()
	var face_3d := Vector3(vis.x, 0.0, vis.y).normalized()
	if face_3d.length_squared() < 0.0001:
		face_3d = Vector3.BACK
	var fwd_dot := face_3d.dot(cam_fwd)
	var side_dot := face_3d.dot(cam_right)
	var ang := rad_to_deg(atan2(absf(side_dot), -fwd_dot))
	var back_diag_w := sin(clampf((ang - 75.0) / 80.0, 0.0, 1.0) * PI)
	return {
		"ang": ang,
		"side_sign": -1.0 if side_dot < 0.0 else 1.0,
		"back_diag_w": back_diag_w,
		"cam_fwd": cam_fwd,
		"cam_right": cam_right,
	}


func _get_custom_hide_far_arm(_default_hide: bool) -> bool:
	if _is_climbing and (_climb_timer / maxf(climb_duration, 0.05)) < 0.82:
		return false
	# Strictly hide FarArm for frame_idx >= 2 (SE..NE, SW..NW, NNE/NNW, and N) — plus above ~21 deg inside SSE/SSW
	if _torso_row_9 >= 2:
		return true
	var info := _get_continuous_ang_info()
	return float(info["ang"]) > 21.0


func _get_custom_pack_off(default_off: Vector3, face_3d: Vector3, _side_w: float) -> Vector3:
	if rig_meta_16.has("angles") and rig_meta_16["angles"].has(str(_torso_row_9)):
		var bp: Array = rig_meta_16["angles"][str(_torso_row_9)].get("backpack_anchor_m", [])
		if bp.size() >= 3:
			var reach := Vector2(float(bp[0]), float(bp[2])).length()
			return -face_3d * reach
	return default_off


func _get_custom_forearm_foreshorten_x(is_far: bool) -> float:
	if is_far:
		return 1.0
	# Continuous smooth foreshortening (0.80 at ENE/WNW..NE/NW) with ZERO sudden jump on sector cross
	var info := _get_continuous_ang_info()
	return lerpf(1.0, 0.80, float(info["back_diag_w"]))


func _get_custom_arm_weapon_pose(
	torso_ref: Vector3,
	face_3d: Vector3,
	arm_aim_3d: Vector3,
	_arm_right: Vector3,
	_char_right: Vector3,
	shoulder_l_pos: Vector3,
	shoulder_r_pos: Vector3,
	target_ready_pos: Vector3,
	target_ready_dir: Vector3,
	aim_weight: float,
	near_is_right: bool
) -> Dictionary:
	var sh_l := shoulder_l_pos
	var sh_r := shoulder_r_pos
	var out_pos := target_ready_pos
	var out_dir := target_ready_dir
	var fs_ov := -1.0

	var info := _get_continuous_ang_info()
	var ang := float(info["ang"])
	var side_sign := float(info["side_sign"])
	var cam_fwd: Vector3 = info["cam_fwd"]
	var cam_right: Vector3 = info["cam_right"]

	if ang < 42.0:
		# S -> SSE/SSW -> SE/SW: arm hangs nearly straight down at thigh & barrel points ~68 deg into ground in LOW_READY
		var eff_aim_w := aim_weight
		var sse_b := smoothstep(8.0, 42.0, ang)
		fs_ov = 1.0 - 0.55 * sse_b

		var lr_rad := deg_to_rad(LOW_READY_ANGLE_DEG)
		var arm_reach := UPPER_ARM_LEN + FOREARM_LEN
		var hip_side_vec := cam_right * (0.042 * side_sign * (1.0 - eff_aim_w))
		var el_rad := deg_to_rad(_aim_elevation_deg)
		var arm_horiz_aim := Vector3(arm_aim_3d.x, 0.0, arm_aim_3d.z).normalized()
		if arm_horiz_aim.length_squared() < 0.0001:
			arm_horiz_aim = face_3d
		var low_s_pos := torso_ref + arm_horiz_aim * 0.115 + hip_side_vec + Vector3(0.0, 0.105 + 0.042 * _crouch_blend, 0.0)
		var combat_s_pos := torso_ref + arm_horiz_aim * (arm_reach * 0.74 * cos(el_rad)) + Vector3(0.0, 0.395 + arm_reach * 0.74 * sin(el_rad) * 0.85, 0.0)
		var s_ready_pos := low_s_pos.lerp(combat_s_pos, eff_aim_w)
		var s_tuck := 1.0 - smoothstep(4.0, 22.0, ang)
		var low_s_dir := (arm_horiz_aim * cos(lr_rad) + Vector3(0.0, -sin(lr_rad), 0.0) - cam_right * (0.28 * side_sign * s_tuck)).normalized()
		var combat_s_dir := (arm_horiz_aim * cos(el_rad) + Vector3.UP * sin(el_rad)).normalized()
		var s_ready_dir := low_s_dir.slerp(combat_s_dir, eff_aim_w).normalized()

		out_pos = s_ready_pos.lerp(target_ready_pos, sse_b)
		out_dir = s_ready_dir.slerp(target_ready_dir, sse_b).normalized()

		# Symmetrical far shoulder tuck INWARD behind chest edge on SSE (+1 -> -X) & SSW (-1 -> +X)
		var tuck_dir := -cam_right * (side_sign * 0.022 * sse_b) + cam_fwd * (0.012 * sse_b)
		if near_is_right:
			sh_l += tuck_dir
		else:
			sh_r += tuck_dir
	else:
		# Continuous E <-> ENE <-> NE & W <-> WNW <-> NW pull-in (no sudden 5.5cm step pop, keep wrist below elbow!)
		var pull_m := 0.044 * float(info["back_diag_w"])
		var arm_inward_x := 0.0
		if rig_meta_16.has("angles") and rig_meta_16["angles"].has(str(_torso_row_9)):
			var aa: Dictionary = rig_meta_16["angles"][str(_torso_row_9)].get("arm_anchor", {})
			arm_inward_x = float(aa.get("x", 0.0))
		if pull_m > 0.001 or absf(arm_inward_x) > 0.0001:
			out_pos = out_pos - arm_aim_3d * pull_m + cam_right * (side_sign * arm_inward_x * 0.45)
			var sh_pull := -face_3d * (pull_m * 0.28) + cam_right * (side_sign * arm_inward_x)
			if near_is_right:
				sh_r += sh_pull
			else:
				sh_l += sh_pull

	return {
		"shoulder_l": sh_l,
		"shoulder_r": sh_r,
		"ready_pos": out_pos,
		"ready_dir": out_dir,
		"front_s_override": fs_ov,
	}


func get_turntable_debug_info() -> Dictionary:
	var cam_fwd := camera_rig.get_horizontal_forward() if is_instance_valid(camera_rig) else Vector3.FORWARD
	var cam_right := camera_rig.get_horizontal_right() if is_instance_valid(camera_rig) else Vector3.RIGHT
	var vis := _get_visual_facing_xz()
	var face_3d := Vector3(vis.x, 0.0, vis.y).normalized()
	if face_3d.length_squared() < 0.0001:
		face_3d = Vector3.BACK
	var fwd_dot := face_3d.dot(cam_fwd)
	var side_dot := face_3d.dot(cam_right)
	var deg := fposmod(rad_to_deg(atan2(side_dot, -fwd_dot)), 360.0)
	const LABELS_R: Array[String] = ["S", "SSE", "SE", "ESE", "E", "ENE", "NE", "NNE", "N"]
	const LABELS_L: Array[String] = ["S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW", "N"]
	var fl := _torso_flip_9 if (_torso_row_9 > 0 and _torso_row_9 < 8) else false
	var lbl := LABELS_L[_torso_row_9] if fl else LABELS_R[_torso_row_9]
	return {
		"rig_name": "16-DIR",
		"angle_deg": deg,
		"sector_label": lbl,
		"frame_idx": _torso_row_9,
		"flip_h": fl,
	}


func _get_custom_16dir_depths(r_is_near: bool) -> Dictionary:
	# Enforced 16-dir depth hierarchy (back + -> front -) from player_rig_meta.json:
	# S..E: Torso behind arms/weapon | ENE/WNW: UpperArm tucked behind Torso & Backpack in front of Forearm/Weapon | NE/NW/NNE/NNW/N: Weapon/Arms strictly behind Torso -> Backpack!
	if rig_meta_16.has("angles") and rig_meta_16["angles"].has(str(_torso_row_9)):
		var dt: Dictionary = rig_meta_16["angles"][str(_torso_row_9)].get("depths", {})
		if not dt.is_empty():
			var d_pk := float(dt.get("backpack", -0.070))
			var d_hd := minf(float(dt.get("head", -0.045)), d_pk - 0.015)
			var d_wp := float(dt.get("weapon", -0.078))
			var du_near := float(dt.get("upper_arm", -0.056))
			var df_near := float(dt.get("forearm_near", -0.086))
			var d_far := float(dt.get("arm_far", float(dt.get("forearm_far", 0.055))))
			var du_l := d_far
			var df_l := d_far
			var du_r := d_far
			var df_r := d_far
			if _torso_row_9 == 0:
				du_l = float(dt.get("upper_arms", -0.055))
				du_r = du_l
				df_l = float(dt.get("forearm_far", -0.072))
				df_r = float(dt.get("forearm_near", -0.096))
			elif _torso_row_9 == 8:
				du_l = d_far; du_r = d_far; df_l = d_far; df_r = d_far
			elif r_is_near:
				du_r = du_near; df_r = df_near
			else:
				du_l = du_near; df_l = df_near
			return {
				"d_pack": d_pk,
				"d_head": d_hd,
				"d_weap": d_wp,
				"d_uarm_l": du_l,
				"d_farm_l": df_l,
				"d_uarm_r": du_r,
				"d_farm_r": df_r,
			}
	return {}


func _get_boot_texture(is_far: bool) -> Texture2D:
	return TEX_BOOT_FAR_16 if is_far else TEX_BOOT_16


func _get_upper_arm_texture(is_far: bool) -> Texture2D:
	return TEX_UPPER_ARM_FAR_16 if is_far else TEX_UPPER_ARM_16


func _get_forearm_texture(is_far: bool) -> Texture2D:
	return TEX_FOREARM_FAR_16 if is_far else TEX_FOREARM_16


func _get_thigh_texture(is_far: bool) -> Texture2D:
	return TEX_THIGH_FAR_16 if is_far else TEX_THIGH_16


func _get_shin_texture(is_far: bool, _use_split: bool) -> Texture2D:
	return TEX_SHIN_FAR_16 if is_far else TEX_SHIN_16


func _get_weapon_row_override(_default_row: int, is_low_s: bool) -> int:
	if is_low_s:
		return 2
	if _torso_row_9 == 1 and aim_weight < 0.45 and (not is_reloading) and (not _is_climbing) and _dodge_timer <= 0.0:
		return 2
	return _torso_row_9


func _get_weapon_grip_off_px(weap_row: int) -> Vector2:
	var wm: Dictionary = rig_meta_16.get("weapon_meta", {}).get(str(clampi(weap_row, 0, 8)), {})
	var arr: Array = wm.get("grip_off_px", [])
	if arr.size() >= 2:
		return Vector2(float(arr[0]), float(arr[1]))
	return super._get_weapon_grip_off_px(clampi(weap_row / 2, 0, 4))


func _get_weapon_muzzle_px(weap_row: int) -> Vector2:
	var wm: Dictionary = rig_meta_16.get("weapon_meta", {}).get(str(clampi(weap_row, 0, 8)), {})
	var arr: Array = wm.get("muzzle_px", [])
	if arr.size() >= 2:
		return Vector2(float(arr[0]), float(arr[1]))
	return super._get_weapon_muzzle_px(clampi(weap_row / 2, 0, 4))


func _get_weapon_cylinder_px(weap_row: int) -> Vector2:
	var wm: Dictionary = rig_meta_16.get("weapon_meta", {}).get(str(clampi(weap_row, 0, 8)), {})
	var arr: Array = wm.get("cylinder_px", [])
	if arr.size() >= 2:
		return Vector2(float(arr[0]), float(arr[1]))
	return super._get_weapon_cylinder_px(clampi(weap_row / 2, 0, 4))


func _get_flashlight_hidden_rear_row() -> int:
	return 8


func _get_custom_weapon_flashlight_local_pos(weap_row: int, weap_flip: bool, actual_grip_px: Vector2) -> Variant:
	var wm: Dictionary = rig_meta_16.get("weapon_meta", {}).get(str(clampi(weap_row, 0, 8)), {})
	var fl: Array = wm.get("flashlight_px", [])
	if fl.size() >= 2:
		var fx_rel := (float(fl[0]) - actual_grip_px.x) * WEAPON_PIXEL_SIZE
		var fy_rel := (actual_grip_px.y - float(fl[1])) * WEAPON_PIXEL_SIZE
		return Vector3(-fx_rel if weap_flip else fx_rel, fy_rel, 0.014)
	return null


func _get_custom_hip_width_m(default_w: float) -> float:
	if _torso_row_9 == 1 and rig_meta_16.has("angles") and rig_meta_16["angles"].has("1"):
		var hw: float = float(rig_meta_16["angles"]["1"].get("hip_half_w_m", default_w))
		return lerpf(hw, maxf(hw, default_w), aim_weight)
	return default_w


func _apply_custom_9dir_frames_and_depth(_row_5: int, _flip_5: bool, d_pack: float) -> float:
	for sp: Sprite3D in [
		torso_sprite, backpack_sprite, pelvis_sprite,
		boot_l_sprite, boot_r_sprite, weapon_sprite,
		upper_arm_l_sprite, forearm_l_sprite, upper_arm_r_sprite, forearm_r_sprite,
		thigh_l_sprite, shin_l_sprite, thigh_r_sprite, shin_r_sprite
	]:
		sp.frame = _torso_row_9
		sp.flip_h = _torso_flip_9
	head_sprite.frame = _head_row_9
	head_sprite.flip_h = _head_flip_9

	# Depth order from player_rig_meta.json (0..8)
	if rig_meta_16.has("angles") and rig_meta_16["angles"].has(str(_torso_row_9)):
		var d_tbl: Dictionary = rig_meta_16["angles"][str(_torso_row_9)].get("depths", {})
		if d_tbl.has("backpack"):
			return float(d_tbl["backpack"])
	match _torso_row_9:
		0: return 0.120
		1: return 0.065
		2, 3, 4: return 0.045
		5: return -0.058
		_: return -0.070


func _apply_shadow_9dir_frames(face_3d: Vector3, sun_fwd: Vector3, sun_right: Vector3) -> void:
	var s_fwd_dot := face_3d.dot(sun_fwd)
	var s_side_dot := face_3d.dot(sun_right)
	var s_ang := rad_to_deg(atan2(absf(s_side_dot), -s_fwd_dot))
	var s_row_9 := clampi(int(round(s_ang / 22.5)), 0, 8)
	var s_flip_9 := (s_side_dot < 0.0) if (s_row_9 > 0 and s_row_9 < 8) else false
	for sp: Sprite3D in [
		head_sprite, torso_sprite, backpack_sprite, pelvis_sprite,
		boot_l_sprite, boot_r_sprite, weapon_sprite,
		upper_arm_l_sprite, forearm_l_sprite, upper_arm_r_sprite, forearm_r_sprite,
		thigh_l_sprite, shin_l_sprite, thigh_r_sprite, shin_r_sprite
	]:
		var sid: int = sp.get_instance_id()
		if _shadow_mirrors.has(sid):
			var dup: Sprite3D = _shadow_mirrors[sid]
			dup.frame = s_row_9
			dup.flip_h = s_flip_9
