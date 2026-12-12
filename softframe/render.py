from __future__ import annotations
import argparse, json, shutil, subprocess
from pathlib import Path
from .scene import render_frame, W, H


def render(output: Path, duration: float=5.0, fps: int=24, make_video: bool=True) -> dict:
    if duration <= 0 or fps <= 0:
        raise ValueError('duration and fps must be positive')
    total=round(duration*fps)
    frames=output/'frames'
    frames.mkdir(parents=True,exist_ok=True)
    for i in range(total):
        render_frame(i,fps).save(frames/f'frame_{i:06d}.png')
    manifest={'engine':'softframe','version':'0.1.0','duration_seconds':duration,'fps':fps,'frame_count':total,'width':W,'height':H,'inbetween_generation':'none','render_method':'deterministic authored curves and layered 2D drawing','frames':'frames/frame_%06d.png'}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2))
    video=output/'softframe_scene.mp4'
    if make_video:
        ffmpeg=shutil.which('ffmpeg')
        if not ffmpeg:
            raise RuntimeError('FFmpeg is required for MP4 export; PNG frames were preserved.')
        cmd=[ffmpeg,'-y','-loglevel','error','-framerate',str(fps),'-i',str(frames/'frame_%06d.png'),'-c:v','libx264','-pix_fmt','yuv420p','-crf','18','-movflags','+faststart',str(video)]
        subprocess.run(cmd,check=True)
        probe=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,r_frame_rate,nb_frames','-show_entries','format=duration','-of','json',str(video)],capture_output=True,text=True)
        if probe.returncode != 0:
            raise RuntimeError('FFprobe could not verify the exported video')
        (output/'video-probe.json').write_text(probe.stdout)
    return {'frames':total,'video':str(video) if make_video else None,'manifest':str(output/'manifest.json')}


def main():
    p=argparse.ArgumentParser(description='Render a CPU-only anime-inspired 2D scene.')
    p.add_argument('--output',default='renders/first-scene')
    p.add_argument('--duration',type=float,default=5.0)
    p.add_argument('--fps',type=int,default=24)
    p.add_argument('--frames-only',action='store_true')
    a=p.parse_args()
    print(json.dumps(render(Path(a.output),a.duration,a.fps,not a.frames_only),indent=2))


if __name__=='__main__':
    main()
