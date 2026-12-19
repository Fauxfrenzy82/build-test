import pytest
from PIL import Image
from softframe.crowd import CrowdAgent, CrowdRenderer
from softframe.scene_layers import SceneLayer, SceneCompositor
from softframe.effects import EffectsRenderer, Particle


def test_scene_compositor_depth_parallax_opacity_and_visibility():
    back=Image.new("RGBA",(8,8),(20,30,40,255))
    front=Image.new("RGBA",(4,4),(220,20,10,255))
    layers=[SceneLayer("front",front,depth=2,offset_x=2),
            SceneLayer("back",back,depth=0)]
    out=SceneCompositor(12,8).render(layers)
    assert out.getpixel((2,2))==(220,20,10,255)
    assert out.getpixel((0,0))==(20,30,40,255)
    hidden=SceneCompositor(12,8).render([SceneLayer("hidden",front,visible=False)])
    assert hidden.getbbox() is None


def test_scene_compositor_rejects_duplicate_names_and_invalid_values():
    image=Image.new("RGBA",(2,2),(255,0,0,255))
    with pytest.raises(ValueError):
        SceneCompositor(4,4).render([SceneLayer("same",image),SceneLayer("same",image)])
    with pytest.raises(ValueError):
        SceneCompositor(4,4).render([SceneLayer("bad",image,opacity=2)])


def test_crowd_renderer_lod_depth_and_motion():
    far=Image.new("RGBA",(20,30),(0,0,0,0))
    from PIL import ImageDraw
    ImageDraw.Draw(far).rectangle((5,2,15,28),fill=(200,30,40,255))
    renderer=CrowdRenderer({"fighter":far})
    agents=[CrowdAgent(10,10,"fighter",scale=1,depth=0),
            CrowdAgent(30,10,"fighter",scale=.5,depth=2,velocity_x=3)]
    out=renderer.render((80,60),agents,time=2,motion_blur=True)
    assert out.getbbox() is not None
    assert renderer._lod_cache
    with pytest.raises(ValueError):
        renderer.render((80,60),[CrowdAgent(0,0,"missing")])


def test_effects_layers_render_transparent_detail_and_validate():
    fx=EffectsRenderer(96,54,supersample=2)
    layers=[fx.glow((48,27),12),fx.speed_lines((5,25),(90,25),10,seed=4),
            fx.slash_trail([(10,45),(35,15),(80,8)]),fx.impact_burst((48,27),20),
            fx.particles([Particle(20,20,5,-3,3,(255,100,30,255))],time=.5,gravity=2)]
    assert all(layer.size==(96,54) and layer.getbbox() for layer in layers)
    with pytest.raises(ValueError):
        fx.impact_burst((0,0),10,rays=2)
    with pytest.raises(ValueError):
        fx.particles([Particle(0,0,0,0,-1,(255,0,0,255))])
