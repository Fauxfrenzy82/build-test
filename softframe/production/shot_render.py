"""Deterministic shot compositor: backgrounds, rigged characters, cels and camera."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image
from ..animation.exposure import ExposureSheet
from ..animation.timeline import Timeline
from ..character_render import CharacterRenderer
from ..drawing.canvas import DrawingCanvas
from .camera import CameraTransform, CameraTrack
from .project import ProductionProject, Shot


class ShotRenderer:
    def __init__(self, project: ProductionProject,
                 characters: dict[str, CharacterRenderer] | None = None,
                 character_timelines: dict[str, Timeline] | None = None,
                 drawings: dict[str, object] | None = None,
                 exposure_sheets: dict[str, ExposureSheet] | None = None,
                 backgrounds: dict[str, Image.Image] | None = None,
                 placements: dict[str, tuple[int,int]] | None = None):
        project.validate()
        self.project=project
        self.characters=characters or {}
        self.character_timelines=character_timelines or {}
        self.drawings=drawings or {}
        self.exposure_sheets=exposure_sheets or {}
        self.backgrounds=backgrounds or {}
        self.placements=placements or {}
        for character_id, renderer in self.characters.items():
            if character_id not in project.character_ids:
                raise ValueError(f"renderer supplied for unregistered character: {character_id}")
            if character_id in self.character_timelines:
                timeline=self.character_timelines[character_id]
                if timeline.fps != project.fps:
                    raise ValueError(f"timeline FPS mismatch for character {character_id}")

    def _background(self, shot: Shot) -> Image.Image:
        size=(self.project.width,self.project.height)
        if not shot.background_path:
            return Image.new("RGBA",size,(0,0,0,0))
        if shot.background_path in self.backgrounds:
            source=self.backgrounds[shot.background_path].convert("RGBA")
        else:
            path=Path(shot.background_path)
            if not path.is_file(): raise FileNotFoundError(f"background not found: {path}")
            with Image.open(path) as opened: source=opened.convert("RGBA")
        # Cover-fit preserves aspect ratio; crop is centered before camera motion.
        scale=max(size[0]/source.width,size[1]/source.height)
        fitted=source.resize((round(source.width*scale),round(source.height*scale)),Image.Resampling.LANCZOS)
        left=(fitted.width-size[0])//2; top=(fitted.height-size[1])//2
        return fitted.crop((left,top,left+size[0],top+size[1]))

    def _cel_layer(self, shot: Shot, frame: int) -> Image.Image:
        size=(self.project.width,self.project.height)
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
            layer=DrawingCanvas(doc).render()
            result=Image.alpha_composite(result,layer)
        return result

    def render_shot(self, shot: Shot, output: str | Path) -> dict:
        frames_dir=Path(output)/"frames"; frames_dir.mkdir(parents=True,exist_ok=True)
        for stale in frames_dir.glob("frame_[0-9][0-9][0-9][0-9][0-9][0-9].png"): stale.unlink()
        # Shot camera x/y are offsets from the project-frame centre; this makes
        # the default (0, 0) a true neutral camera regardless of project size.
        default_camera=CameraTransform(self.project.width/2+float(shot.camera.get("x",0.0)),
            self.project.height/2+float(shot.camera.get("y",0.0)),
            float(shot.camera.get("zoom",1.0)),float(shot.camera.get("rotation",0.0)))
        camera_track=CameraTrack()
        raw_keys=shot.camera.get("keyframes",[])
        if raw_keys:
            from .camera import CameraKeyframe
            camera_track=CameraTrack([CameraKeyframe(int(k["frame"]),
                CameraTransform(self.project.width/2+float(k.get("x",0.0)),
                    self.project.height/2+float(k.get("y",0.0)),
                    float(k.get("zoom",default_camera.zoom)),float(k.get("rotation",default_camera.rotation))),
                k.get("interpolation","smooth")) for k in raw_keys])
        for local_frame in range(shot.duration_frames):
            canvas=self._background(shot)
            canvas=Image.alpha_composite(canvas,self._cel_layer(shot,local_frame))
            for character_id in shot.character_ids:
                renderer=self.characters.get(character_id)
                if renderer is None: raise ValueError(f"missing character renderer: {character_id}")
                timeline=self.character_timelines.get(character_id)
                poses=timeline.sample(min(local_frame,timeline.duration_frames-1)) if timeline else None
                sprite=renderer.render(poses)
                x,y=self.placements.get(character_id,((self.project.width-sprite.width)//2,
                                                       (self.project.height-sprite.height)//2))
                canvas.alpha_composite(sprite,(int(x),int(y)))
            camera=camera_track.sample(local_frame,default_camera)
            final=camera.apply(canvas,(self.project.width,self.project.height))
            final.save(frames_dir/f"frame_{local_frame:06d}.png",format="PNG")
        manifest={"engine":"softframe","kind":"production-shot","project_id":self.project.id,
            "scene_id":next((s.id for s in self.project.scenes if shot in s.shots),None),
            "shot_id":shot.id,"shot_name":shot.name,"fps":self.project.fps,
            "frame_count":shot.duration_frames,"width":self.project.width,"height":self.project.height,
            "tracks":["background","authored-cels","characters","camera"],"video_exported":False,
            "inbetween_generation":"none","frames":"frames/frame_%06d.png"}
        Path(output).mkdir(parents=True,exist_ok=True)
        (Path(output)/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        return {"frames":shot.duration_frames,"manifest":str(Path(output)/"manifest.json")}

    def render_project(self, output: str | Path) -> list[dict]:
        root=Path(output); root.mkdir(parents=True,exist_ok=True); results=[]
        for scene_index,scene in enumerate(self.project.scenes):
            for shot_index,shot in enumerate(scene.shots):
                target=root/f"scene_{scene_index:03d}_shot_{shot_index:03d}"
                results.append(self.render_shot(shot,target))
        return results
