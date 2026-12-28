// A read-only report for an already rendered 3D pane. The caller picks the nearest
// intended view; supersampled intermediate buffers are not the final output size.
function textureInspectionRecord(renderer, camera, target, pivot, pane, digest, imageHeight) {
  if (!renderer || !camera || !pivot || !pane || !target) throw Error('Render the pane before inspecting its camera')
  const box=pane.getBoundingClientRect(), gl=renderer.getContext()
  const matrix=pivot.matrixWorld.toArray()
  if (!box.width || !box.height) throw Error('Select a visible 3D pane')
  const visible=Math.max(1,Math.round(box.height*(devicePixelRatio||1)))
  const finalHeight=imageHeight??visible
  if (!Number.isInteger(finalHeight)||finalHeight<1) throw Error('Supply the final visible pixel height')
  const optics=camera.isPerspectiveCamera
    ?{projection:'perspective',eye:camera.position.toArray(),target:target.toArray(),fov_y_deg:camera.getEffectiveFOV()}
    :{projection:'orthographic',height_m:(camera.top-camera.bottom)/camera.zoom}
  const max=gl.getParameter(gl.MAX_TEXTURE_SIZE)
  const buffer=Math.max(1,Math.round(box.height*renderer.getPixelRatio()))
  return {asset_sha256:digest,max_texture_size:max,framebuffer_height:buffer,visible_height:visible,
    maximum_anisotropy:renderer.capabilities.getMaxAnisotropy(),pixel_ratio:renderer.getPixelRatio(),
    view:{camera:{...optics,model_to_viewer:matrix},height_px:finalHeight,texels_per_pixel:1}}
}
