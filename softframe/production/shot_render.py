"""Deterministic shot compositor: backgrounds, rigged characters, cels and camera."""
from __future__ import annotations
import json
import shutil
import tempfile
from pathlib import Path
from PIL import Image
from ..animation.exposure import ExposureSheet
from ..animation.timeline import Timeline
from ..character_render import CharacterRenderer
from ..drawing.canvas import DrawingCanvas
from ..video import export_video
from .camera import CameraTransform, CameraTrack
from .project import ProductionProject, Shot


class ShotRenderer:
    def __init__(self, project: ProductionProject,
                 characters: dict[str, CharacterRenderer] | None = None,
                 character_timelines: dict[str, Timeline] | None = None,
                 drawings: dict[str, object] | None = None,
                 exposure_sheets: dict[str, ExposureSheet] | None = None,
                 backgrounds: dict[str, Image.Image | list[dict]] | None = None,
                 placements: dict[str, tuple[int,int]] | None = None,
                 overlays: dict[str, list[Image.Image]] | None = None):
        project.validate()
        self.project=project
        self.characters=characters or {}
        self.character_timelines=character_timelines or {}
        self.drawings=drawings or {}
        self.exposure_sheets=exposure_sheets or {}
        self.backgrounds=backgrounds or {}
        self.placements=placements or {}
        self.overlays=overlays or {}
        for shot_id, frames in self.overlays.items():
            if shot_id not in {shot.id for scene in project.scenes for shot in scene.shots}:
                raise ValueError(f"overlay supplied for unknown shot: {shot_id}")
            if not isinstance(frames,list) or any(not isinstance(frame,Image.Image) for frame in frames):
                raise ValueError("shot overlays must be lists of Pillow images")
        for character_id, renderer in self.characters.items():
            if character_id not in project.character_ids:
                raise ValueError(f"renderer supplied for unregistered character: {character_id}")
            if character_id in self.character_timelines:
                timeline=self.character_timelines[character_id]
                if timeline.fps != project.fps:
                    raise ValueError(f"timeline FPS mismatch for character {character_id}")

    def _background(self, shot: Shot, quality_scale: int = 1) -> Image.Image:
        size=(self.project.width*quality_scale,self.project.height*quality_scale)
        if not shot.background_path:
            return Image.new("RGBA",size,(0,0,0,0))
        if shot.background_path in self.backgrounds:
            source=self.backgrounds[shot.background_path]
        else:
            path=Path(shot.background_path)
            if not path.is_file(): raise FileNotFoundError(f"background not found: {path}")
            with Image.open(path) as opened: source=opened.convert("RGBA")
        if isinstance(source,(list,tuple)):
            composite=Image.new("RGBA",size,(0,0,0,0))
            for plane in source:
                if not isinstance(plane,dict) or not isinstance(plane.get("image"),Image.Image):
                    raise ValueError("background planes require an image entry")
                image=plane["image"].convert("RGBA")
                factor=float(plane.get("scale",1.0)); opacity=float(plane.get("opacity",1.0))
                if factor<=0 or not 0<=opacity<=1:
                    raise ValueError("background plane scale and opacity are out of range")
                if factor!=1:
                    image=image.resize((max(1,round(image.width*factor)),
                                        max(1,round(image.height*factor))),Image.Resampling.LANCZOS)
                if quality_scale>1:
                    image=image.resize((image.width*quality_scale,image.height*quality_scale),Image.Resampling.LANCZOS)
                if opacity<1:
                    image.putalpha(image.getchannel("A").point(lambda a:round(a*opacity)))
                x=round(float(plane.get("x",(self.project.width-image.width/quality_scale)//2))*quality_scale)
                y=round(float(plane.get("y",(self.project.height-image.height/quality_scale)//2))*quality_scale)
                composite.alpha_composite(image,(x,y))
            return composite
        source=source.convert("RGBA")
        scale=max(size[0]/source.width,size[1]/source.height)
        fitted=source.resize((round(source.width*scale),round(source.height*scale)),Image.Resampling.LANCZOS)
        left=(fitted.width-size[0])//2; top=(fitted.height-size[1])//2
        return fitted.crop((left,top,left+size[0],top+size[1]))

    def _cel_layer(self, shot: Shot, frame: int, quality_scale: int = 1, cache: dict | None = None) -> Image.Image:
        size=(self.project.width*quality_scale,self.project.height*quality_scale)
        result=Image.new("RGBA",size,(0,0,0,0))
        sheet=self.exposure_sheets.get(shot.id)
        if sheet is None: return result
        if sheet.fps != self.project.fps: raise ValueError("exposure sheet FPS differs from project FPS")
        if frame >= sheet.duration_frames: return result
        for track in sheet.tracks:
            exposure=track.cel_at(frame)
            if exposure is None: continue
            doc=self.drawings.get(exposure.drawing_document_id)
            if doc is None: raise ValueError(f"missing cel drawing: {exposure.drawing_document_id}")
            if (doc.width,doc.height)!=(self.project.width,self.project.height):
                raise ValueError(f"cel dimensions differ from project canvas: {exposure.drawing_document_id}")
            cache_key=(exposure.drawing_document_id,quality_scale)
            if cache is not None and cache_key in cache:
                layer=cache[cache_key]
            else:
                layer=DrawingCanvas(doc,scale=quality_scale).render()
                if cache is not None: cache[cache_key]=layer
            result=Image.alpha_composite(result,layer)
        return result

    def render_shot(self, shot: Shot, output: str | Path, quality_scale: int = 1) -> dict:
        if not isinstance(quality_scale,int) or not 1 <= quality_scale <= 6:
            raise ValueError("quality_scale must be an integer between 1 and 6")
        frames_dir=Path(output)/"frames"; frames_dir.mkdir(parents=True,exist_ok=True)
        for stale in frames_dir.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"): stale.unlink()
        default_camera=CameraTransform((self.project.width/2+float(shot.camera.get("x",0.0)))*quality_scale,
            (self.project.height/2+float(shot.camera.get("y",0.0)))*quality_scale,
            float(shot.camera.get("zoom",1.0)),float(shot.camera.get("rotation",0.0)))
        camera_track=CameraTrack()
        raw_keys=shot.camera.get("keyframes",[])
        cel_cache={}
        scaled_characters={}
        for character_id in shot.character_ids:
            renderer=self.characters.get(character_id)
            if renderer is not None:
                scaled_characters[character_id]=CharacterRenderer(
                    renderer.document,renderer.character,
                    scale=renderer.scale*quality_scale,meshes=renderer.meshes,
                )
        if raw_keys:
            from .camera import CameraKeyframe
            camera_track=CameraTrack([CameraKeyframe(int(k["frame"]),
                CameraTransform((self.project.width/2+float(k.get("x",0.0)))*quality_scale,
                    (self.project.height/2+float(k.get("y",0.0)))*quality_scale,
                    float(k.get("zoom",default_camera.zoom)),float(k.get("rotation",default_camera.rotation))),
                k.get("interpolation","smooth")) for k in raw_keys])
        for local_frame in range(shot.duration_frames):
            canvas=self._background(shot,quality_scale)
            canvas=Image.alpha_composite(canvas,self._cel_layer(shot,local_frame,quality_scale,cel_cache))
            for character_id in shot.character_ids:
                renderer=self.characters.get(character_id)
                if renderer is None: raise ValueError(f"missing character renderer: {character_id}")
                timeline=self.character_timelines.get(character_id)
                poses=timeline.sample(min(local_frame,timeline.duration_frames-1)) if timeline else None
                sprite=scaled_characters[character_id].render(poses)
                x,y=self.placements.get(character_id,((self.project.width-sprite.width//quality_scale)//2,
                                                       (self.project.height-sprite.height//quality_scale)//2))
                canvas.alpha_composite(sprite,(round(x*quality_scale),round(y*quality_scale)))
            overlay_frames=self.overlays.get(shot.id,[])
            if local_frame < len(overlay_frames):
                overlay=overlay_frames[local_frame].convert("RGBA")
                target_size=(self.project.width*quality_scale,self.project.height*quality_scale)
                if overlay.size!=target_size:
                    overlay=overlay.resize(target_size,Image.Resampling.LANCZOS)
                canvas=Image.alpha_composite(canvas,overlay)
            camera=camera_track.sample(local_frame,default_camera)
            high=camera.apply(canvas,(self.project.width*quality_scale,self.project.height*quality_scale))
            final=high.resize((self.project.width,self.project.height),Image.Resampling.LANCZOS) if quality_scale>1 else high
            final.save(frames_dir/f"frame_{local_frame:06d}.png",format="PNG")
        manifest={"engine":"softframe","kind":"production-shot","project_id":self.project.id,
            "scene_id":next((s.id for s in self.project.scenes if shot in s.shots),None),
            "shot_id":shot.id,"shot_name":shot.name,"fps":self.project.fps,
            "frame_count":shot.duration_frames,"width":self.project.width,"height":self.project.height,
            "tracks":["background","authored-cels","characters"]+(["foreground-overlays"] if shot.id in self.overlays else [])+["camera"],"video_exported":False,
            "audio_included":False,"inbetween_generation":"none","quality_scale":quality_scale,"frames":"frames/frame_%06d.png"}
        Path(output).mkdir(parents=True,exist_ok=True)
        (Path(output)/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        return {"frames":shot.duration_frames,"manifest":str(Path(output)/"manifest.json")}

    def render_shot_video(self, shot: Shot, output: str | Path,
                          audio_path: str | Path | None = None,
                          max_bytes: int | None = None, loop_audio: bool = False,
                          quality_scale: int = 1) -> dict:
        """Render one production shot directly to a verified MP4."""
        with tempfile.TemporaryDirectory(prefix="softframe-shot-") as temporary:
            rendered=self.render_shot(shot,Path(temporary)/"shot",quality_scale=quality_scale)
            result=export_video(Path(temporary)/"shot"/"frames",output,self.project.fps,
                                audio_path,max_bytes,loop_audio)
            manifest=json.loads(Path(rendered["manifest"]).read_text(encoding="utf-8"))
        manifest.update({"video_exported":True,"audio_included":result["audio_included"],
                         "video_file":str(output),"video_bytes":result["bytes"],
                         "max_video_bytes":max_bytes})
        manifest_path=Path(output).with_suffix(".manifest.json")
        manifest_path.parent.mkdir(parents=True,exist_ok=True)
        manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        result["manifest"]=str(manifest_path)
        return result

    def render_project_video(self, output: str | Path,
                             audio_path: str | Path | None = None,
                             max_bytes: int | None = None, loop_audio: bool = False,
                             quality_scale: int = 1) -> dict:
        """Render every project shot in order, concatenate frames, then mux one soundtrack."""
        with tempfile.TemporaryDirectory(prefix="softframe-project-") as temporary:
            root=Path(temporary); combined=root/"frames"; combined.mkdir()
            cursor=0; shot_results=[]
            for scene_index,scene in enumerate(self.project.scenes):
                for shot_index,shot in enumerate(scene.shots):
                    target=root/f"scene_{scene_index:03d}_shot_{shot_index:03d}"
                    rendered=self.render_shot(shot,target,quality_scale=quality_scale)
                    for frame in sorted((target/"frames").glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png")):
                        shutil.copyfile(frame,combined/f"frame_{cursor:06d}.png")
                        cursor+=1
                    shot_results.append({"scene":scene.name,"shot":shot.name,"frames":rendered["frames"]})
            if cursor == 0:
                raise ValueError("production project contains no rendered shots")
            result=export_video(combined,output,self.project.fps,audio_path,max_bytes,loop_audio)
        manifest={"engine":"softframe","kind":"production-project-video","project_id":self.project.id,
                  "project_name":self.project.name,"fps":self.project.fps,"frame_count":cursor,
                  "duration_seconds":cursor/self.project.fps,"shots":shot_results,
                  "video_exported":True,"audio_included":result["audio_included"],
                  "video_bytes":result["bytes"],"max_video_bytes":max_bytes,"quality_scale":quality_scale}
        manifest_path=Path(output).with_suffix(".manifest.json")
        manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        result["manifest"]=str(manifest_path)
        return result


    def render_project(self, output: str | Path) -> list[dict]:
        """Render every project shot to PNG frames without encoding a video."""
        root=Path(output); root.mkdir(parents=True,exist_ok=True); results=[]
        for scene_index,scene in enumerate(self.project.scenes):
            for shot_index,shot in enumerate(scene.shots):
                target=root/f"scene_{scene_index:03d}_shot_{shot_index:03d}"
                results.append(self.render_shot(shot,target))
        return results
