"""Bakes the room's bounced light with Cycles. Run inside Blender:  blender -b -P pipeline/bake.py
Direct sunlight is left out of the map: the page draws that live, so Meeko and the furniture cast real shadows."""
import bpy, os, sys, time, numpy as np
HERE = os.environ.get('MEEKO_PIPE') or os.path.dirname(os.path.abspath(__file__)); WEB = os.path.join(HERE, '..', 'web', 'assets'); RES, SPP = int(os.environ.get('MEEKO_LM', 4096)), int(os.environ.get('MEEKO_SPP', 512))
SUN, SUNDIR = (6.5, (1., .80, .52)), np.array([-.80, .62, .30])
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; cy = sc.cycles
try:
    pr = bpy.context.preferences.addons['cycles'].preferences
    for k in ('OPTIX', 'CUDA'):
        try: pr.compute_device_type = k; pr.get_devices(); break
        except TypeError: pass
    gpu = [d for d in pr.devices if d.type != 'CPU']
    for d in pr.devices: d.use = d.type != 'CPU'
    if gpu: cy.device = 'GPU'; print('GPU', gpu[0].name)
except Exception as e: print('CPU', e)
Z = np.load(os.path.join(HERE, 'build', 'room.npz')); img = bpy.data.images.new('lm', RES, RES, float_buffer=True, alpha=True); img.colorspace_settings.name = 'Non-Color'
b = lambda P: np.stack([P[:, 0], -P[:, 2], P[:, 1]], -1); objs = []
for m, t in zip(Z['names'], Z['tex']):
    m, t = str(m), str(t); P, I, L, T, C, N = (Z[m + '_' + k] for k in 'PILTCN'); me = bpy.data.meshes.new(m); me.from_pydata(b(P).tolist(), [], I.tolist()); lo = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lo)
    for n, uv in (('LM', L), ('T', T)): l = me.uv_layers.new(name=n); l.data.foreach_set('uv', uv[lo].astype(np.float32).ravel())
    ca = me.color_attributes.new('C', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', np.c_[C, np.ones(len(C))].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.normals_split_custom_set_from_vertices(b(N).tolist())
    ma = bpy.data.materials.new(m); ma.use_nodes = True; nt = ma.node_tree; nt.nodes.clear(); new = nt.nodes.new; o = new('ShaderNodeOutputMaterial'); d = new('ShaderNodeBsdfDiffuse'); a = new('ShaderNodeVertexColor'); a.layer_name = 'C'; col = a.outputs[0]
    if t:
        uv = new('ShaderNodeUVMap'); uv.uv_map = 'T'; tx = new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(os.path.join(WEB, 'tex', t + '.jpg')); nt.links.new(uv.outputs[0], tx.inputs[0]); mx = new('ShaderNodeVectorMath'); mx.operation = 'MULTIPLY'; nt.links.new(tx.outputs[0], mx.inputs[0]); nt.links.new(col, mx.inputs[1]); col = mx.outputs[0]
    nt.links.new(col, d.inputs[0]); sh = d.outputs[0]
    if m == 'curtain': tr = new('ShaderNodeBsdfTranslucent'); nt.links.new(col, tr.inputs[0]); mi = new('ShaderNodeMixShader'); mi.inputs[0].default_value = .4; nt.links.new(sh, mi.inputs[1]); nt.links.new(tr.outputs[0], mi.inputs[2]); sh = mi.outputs[0]
    if m == 'glow': e = new('ShaderNodeEmission'); nt.links.new(col, e.inputs[0]); e.inputs[1].default_value = 5.; ad = new('ShaderNodeAddShader'); nt.links.new(sh, ad.inputs[0]); nt.links.new(e.outputs[0], ad.inputs[1]); sh = ad.outputs[0]
    nt.links.new(sh, o.inputs[0]); im = new('ShaderNodeTexImage'); im.image = img; l2 = new('ShaderNodeUVMap'); l2.uv_map = 'LM'; nt.links.new(l2.outputs[0], im.inputs[0]); nt.nodes.active = im
    me.materials.append(ma); me.uv_layers.active = me.uv_layers['LM']; ob = bpy.data.objects.new(m, me); sc.collection.objects.link(ob); objs.append(ob)
from mathutils import Vector
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground'); bg.inputs[0].default_value = (.72, .86, 1., 1); bg.inputs[1].default_value = 3.2
su = bpy.data.lights.new('sun', 'SUN'); su.energy = SUN[0]; su.color = SUN[1]; su.angle = .01; so = bpy.data.objects.new('sun', su); sc.collection.objects.link(so); v = Vector((SUNDIR[0], -SUNDIR[2], SUNDIR[1])); so.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
for a, c in ((-1.35, 1.24), (1.15, 1.24)):              # portals make the windows sample cleanly
    al = bpy.data.lights.new('p', 'AREA'); al.shape = 'RECTANGLE'; al.size, al.size_y = 1.2, 1.6; al.cycles.is_portal = True; ao = bpy.data.objects.new('p', al); sc.collection.objects.link(ao); ao.location = (-3.84, -a, 1.32); ao.rotation_euler = Vector((-1, 0, 0)).to_track_quat('Z', 'Y').to_euler()
cy.samples = SPP; cy.use_denoising = False; cy.max_bounces = 10; cy.diffuse_bounces = 10; cy.sample_clamp_indirect = 6; cy.use_adaptive_sampling = False; sc.render.bake.margin = 3; sc.render.bake.margin_type = 'EXTEND'
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]; tot = 0
for filt, sun in (({'INDIRECT'}, True), ({'DIRECT'}, False)):
    so.hide_render = not sun; so.hide_viewport = not sun; t = time.time(); bpy.context.view_layer.update(); bpy.ops.object.bake(type='DIFFUSE', pass_filter=filt, use_clear=True, target='IMAGE_TEXTURES', margin=3); a = np.empty(RES * RES * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(RES, RES, 4)[..., :3].copy(); tot = tot + a; print(filt, 'mean', a.mean(), round(time.time() - t), 's', flush=True)
np.save(os.path.join(HERE, 'build', 'lightmap.npy'), tot.astype(np.float16)); print('baked')
