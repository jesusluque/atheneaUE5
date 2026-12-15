# Copyright (c) 2026 jesus luque.
# A camera turning round a sequence of clouds (a level made by
# setup_sequence.py: a medium's frames from athenea vdb2splat), for a video
# whose frame rate is measured, as fly_sequence.py makes one for a flight:
#   py orbit_sequence.py LEVEL NAME SECONDS RESX RESY [DEGREES] [--quit]
# SECONDS 0: the sequence's own length (its frames over its frames a second).
# - /Game/Mrq/Seq_NAME at 30 fps, SECONDS long: a cine camera that turns
#   DEGREES (default 120) round the cloud's bounds, 2.6 of its radii away and
#   half a radius above, and the splat component's SequenceTime keyed from 0
#   to SECONDS (its own playback off), so the shot's frame k shows the cloud
#   of time k / 30;
# - a sequence actor in LEVEL that plays it, looping, when the level begins
#   (-game: the CSV profiler's run, ue_time.sh / -benchmark -fps=30 for fixed
#   steps, CSV frame k is the shot's frame k modulo its length);
# - /Game/Mrq/Cfg_NAME: deferred, PNG at RESX x RESY into shots/mrq_NAME, no
#   AA nor motion blur, 8 warm-up frames.
# The camera frames the component's bounds as they are when the level is
# loaded (setup_sequence.py leaves the last frame there: the largest).
import unreal, math, sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
level, name, seconds, resx, resy = args[0], args[1], float(args[2]), int(args[3]), int(args[4])
degrees = float(args[5]) if len(args) > 5 else 120.0
fps = 30

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
les.load_level(level)
splat = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.GaussianSplatActor)][0]
comp = splat.get_editor_property("gaussian_splat_component")
origin, extent, _ = unreal.SystemLibrary.get_component_bounds(comp)
r = max(extent.x, extent.y, extent.z)
if seconds <= 0:
    seconds = len(comp.get_editor_property("sequence_frames")) / comp.get_editor_property("sequence_frames_per_second")

# A sequence actor of an earlier run goes: the level keeps one.
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.LevelSequenceActor):
        eas.destroy_actor(a)

frames = int(round(seconds * fps))

seq_name = "Seq_" + name
if unreal.EditorAssetLibrary.does_asset_exist("/Game/Mrq/" + seq_name):
    unreal.EditorAssetLibrary.delete_asset("/Game/Mrq/" + seq_name)
seq = tools.create_asset(seq_name, "/Game/Mrq", unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
seq.set_display_rate(unreal.FrameRate(fps, 1))
seq.set_playback_start(0)
seq.set_playback_end(frames)

cam = eas.spawn_actor_from_class(unreal.CineCameraActor, origin)
cc = cam.get_cine_camera_component()
fb = cc.get_editor_property("filmback")
fb.sensor_width, fb.sensor_height = 36.0, 36.0 * resy / resx
cc.set_editor_property("filmback", fb)
cc.set_editor_property("current_focal_length", 31.18)   # 60 degrees across
focus = cc.get_editor_property("focus_settings")
focus.focus_method = unreal.CameraFocusMethod.DISABLE
cc.set_editor_property("focus_settings", focus)
binding = seq.add_spawnable_from_instance(cam)
eas.destroy_actor(cam)
section = binding.add_track(unreal.MovieScene3DTransformTrack).add_section()
section.set_range(0, frames)
channels = section.get_all_channels()   # location x y z, rotation x y z
start = math.pi   # from -x, where setup_sequence.py's player camera is
prev_yaw = None
for f in range(frames + 1):
    x = f / frames
    a = start + math.radians(degrees) * x * x * (3 - 2 * x)
    eye = unreal.Vector(origin.x + 2.6 * r * math.cos(a), origin.y + 2.6 * r * math.sin(a), origin.z + 0.5 * r)
    rot = unreal.MathLibrary.find_look_at_rotation(eye, origin)
    yaw = rot.yaw
    if prev_yaw is not None:
        while yaw - prev_yaw > 180: yaw -= 360
        while yaw - prev_yaw < -180: yaw += 360
    prev_yaw = yaw
    for c, v in zip(channels[:6], [eye.x, eye.y, eye.z, rot.roll, rot.pitch, yaw]):
        c.add_key(unreal.FrameNumber(f), v, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)

# The clouds driven by the shot: SequenceTime from 0 to SECONDS.
comp.set_editor_property("sequence_playing", False)
actor_binding = seq.add_possessable(splat)
comp_binding = seq.add_possessable(comp)
comp_binding.set_parent(actor_binding)
track = comp_binding.add_track(unreal.MovieSceneFloatTrack)
track.set_property_name_and_path("SequenceTime", "SequenceTime")
time_section = track.add_section()
time_section.set_range(0, frames)
channel = time_section.get_all_channels()[0]
channel.add_key(unreal.FrameNumber(0), 0.0, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
channel.add_key(unreal.FrameNumber(frames), seconds, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)

cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
cut.set_range(0, frames)
cut.set_camera_binding_id(seq.get_binding_id(binding))
unreal.EditorAssetLibrary.save_loaded_asset(seq)

player = eas.spawn_actor_from_class(unreal.LevelSequenceActor, unreal.Vector(0, 0, 0))
player.set_sequence(seq)
ps = player.get_editor_property("playback_settings")
ps.auto_play = True
loop = ps.loop_count
loop.value = -1
ps.loop_count = loop
player.set_editor_property("playback_settings", ps)
les.save_current_level()

cfg_name = "Cfg_" + name
if unreal.EditorAssetLibrary.does_asset_exist("/Game/Mrq/" + cfg_name):
    unreal.EditorAssetLibrary.delete_asset("/Game/Mrq/" + cfg_name)
cfg = tools.create_asset(cfg_name, "/Game/Mrq", unreal.MoviePipelinePrimaryConfig, None)
cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
out.output_directory = unreal.DirectoryPath("{project_dir}/../shots/mrq_" + name)
out.output_resolution = unreal.IntPoint(resx, resy)
out.file_name_format = "{frame_number}"
aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
aa.override_anti_aliasing = True
aa.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_NONE
aa.spatial_sample_count = 1
aa.engine_warm_up_count = 8
aa.render_warm_up_count = 8
cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
cv.add_or_update_console_variable("r.MotionBlurQuality", 0.0)
unreal.EditorAssetLibrary.save_loaded_asset(cfg)
unreal.log_warning("athenea: orbit %s in %s, %d frames, %g degrees" % (seq_name, level, frames, degrees))
if "--quit" in sys.argv:
    unreal.SystemLibrary.quit_editor()
