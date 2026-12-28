"""Material-aware AO grading and a reversible, local roughness correction.
All fields are linear data. Re-evaluate from the untouched stage, never the output.
No Blender, image, scene naming or material-library dependency.
"""
import numpy as np
from typing import NamedTuple

# [maximum darkness, local contrast bias, dry seat, burnish, fold]
# Limits are response defaults, not measured albedos or BRDF constants.
PROFILES = {
    'neutral': (.92,  .00, .060, .046, .00),
    'paint':   (.88, -.01, .084, .047, .00),
    'metal':   (.91,  .04, .077, .065, .00),
    'textile': (.75, -.14, .037, .018, .043),
    'rubber':  (.81, -.10, .044, .018, .00),
    'wood':    (.85, -.05, .063, .037, .00),
    'stone':   (.91,  .03, .073, .022, .00),
    'leather': (.81, -.07, .054, .043, .022),
    'ceramic': (.86, -.04, .054, .038, .00),
    'protected': (1., 0., 0., 0., 0.),
}
# Absolute perceptual-roughness units at a strongly sheltered, proven dry seat.
# Soft response ceilings are artistic defaults, never floors or clamps on the input.
CONTACT_LIFT = .30
# Additional contrast on real occluders only. Independent of CONTACT_LIFT.
# A value of 0 recovers the previous grade, never a re-graded export.
DEPTH_GAIN = .78
CEILING = dict(neutral=.960, paint=.958, metal=.938, textile=.988, rubber=.965,
               wood=.965, stone=.980, leather=.949, ceramic=.932, protected=1.)

def retention(near, wide):
    """Legacy surface_fields.mix retention. See assembly/isolated parity test.
    Short-range shelter retains dirt. A sealed gap receives very little incoming dust.
    """
    return (.82+.47*np.clip(1-wide,0,1)+.21*(1-near))*(.3+.7*np.clip(wide/.19,0,1))

def _lift(contact_lift):
    value=_check(contact_lift,'contact_lift',0.,.35)
    if value.ndim or value.dtype.kind=='b':raise ValueError('Use a scalar contact_lift from 0 to 0.35')
    return float(value)

def extra_roughness(g, profile, ao, seat, slide, fold, keep, valid, protect, contact_lift):
    """Enhance a verified positive response. AO affects weight only, never sign.
    This is an authoring rule, not lighting or the GGX alpha transform.
    """
    # Soft boundaries reduce the risk of a uniform line at the edge of the seat.
    dry=np.maximum(_s(seat,0.,.89), _s(fold,0.,.71))
    clean=1.-_s(slide,0.,.18)
    amount=np.minimum(1.,(1.-ao)*keep)
    extra=contact_lift*valid*(1.-protect)*dry*clean*amount*_s(1.-ao,.075,.185)
    # Preserve gradient near a matte limit. The remaining headroom constrains only
    # our new positive term. Never lower an approved value even when over ceiling.
    room=np.maximum(CEILING[profile]-g,0.)
    return np.minimum(extra,.88*room)

class Result(NamedTuple):
    ao: np.ndarray
    roughness: np.ndarray
    base_roughness: np.ndarray
    support: np.ndarray
    delta: np.ndarray

def _check(x, label, lo=0., hi=1.):
    y=np.asarray(x)
    if y.dtype.kind not in 'fibu' or not np.isfinite(y).all() or (y.size and (y.min()<lo or y.max()>hi)):
        raise ValueError(f'{label} outside [{lo}, {hi}] or non-finite')
    return y

def _s(t,a,b):
    u=np.clip((t-a)/(b-a),0,1)
    return u*u*(3-2*u)

def grade(ao, near, wide, *, profile='neutral', art=0., confidence=0., fixed=0.,
          sliding=0., fold=0., valid=1., protect=0., amount=1., depth_gain=DEPTH_GAIN):
    """Grade only actual geometric shadow. An art assessment gates the local response.
    near and wide are raw visibility, white=open. ao already includes its contrast curve.
    """
    if profile not in PROFILES: raise ValueError('Unknown receiver profile '+str(profile))
    depth=_check(depth_gain,'depth_gain',0.,1.)
    if depth.ndim or depth.dtype.kind=='b':raise ValueError('Use scalar depth_gain in [0, 1]')
    cap,bias,*_=PROFILES[profile]
    a=_check(ao,'ao')
    n,w=(_check(x,k) for x,k in ((near,'near'),(wide,'wide')))
    art=_check(art,'art',-1.)
    confidence=_check(confidence,'confidence')
    fixed,sliding,fold,valid,protect,amount=(_check(v,k) for k,v in zip(
        ('fixed','sliding','fold','valid','protect','amount'),(fixed,sliding,fold,valid,protect,amount)))
    if profile=='protected' or (amount.ndim==0 and amount==0):return a.copy()
    cavity=1.-a
    short=1.-n
    broad=1.-w
    # Distinguish narrow contacts from cast illumination / broad external shading.
    local=np.clip(short/np.maximum(broad,.025),0.,1.)
    contact=np.maximum(fixed,sliding)
    weight=amount*valid*(1.-protect)*_s(np.maximum(short,broad),.009,.135)
    gain=bias-.19*(1.-local)+.12*local+.17*fixed+.08*sliding+.075*fold
    gain+=.24*art*confidence*(.25+.50*local+.25*contact)
    graded=cavity+gain*cavity*(1.-cavity)
    # Soft black shoulder affects only the final tail. Do not re-apply AO contrast.
    knee=cap-.090
    target=np.minimum(graded,knee)+.09*(-np.expm1(-np.maximum(graded-knee,0.)/.09))
    # Stronger midtones and penumbra, with room for indirect fill under
    # open and sealed parts. Keep the existing material-dependent black floor.
    # The extra response is bounded by cap - target. The derivative of the
    # remap stays positive for a fixed mask, so dark detail is not flattened.
    if depth>0:
        influence=.60+.23*local+.12*contact+.05*fold
        permission=1.+.36*np.minimum(0.,art*confidence)
        target=target+depth*influence*permission*target*np.maximum(0.,1.-target/cap)
    return np.where(weight>0,np.clip(a+weight*(cavity-target),0.,1.),a).astype(np.result_type(a,np.float32))

def layer(base_roughness, final_ao, *, profile='neutral', fixed=0., sliding=0.,
          fold=0., residue=0., valid=1., protect=0., strength=1.,
          contact_lift=CONTACT_LIFT, keep=1.):
    """One independent signed layer. AO selects strength, never a mechanism or a sign.
    Inputs are read-only. Off / unsupported pixels remain bit-identical, including 0 and 1.
    """
    if profile not in PROFILES: raise ValueError('Unknown receiver profile '+str(profile))
    _,_,dry,burnish,soft=PROFILES[profile]
    g=_check(base_roughness,'base_roughness')
    a=_check(final_ao,'final_ao')
    fixed,sliding,fold,residue,valid,protect,strength=(_check(v,k) for k,v in zip(
        ('fixed','sliding','fold','residue','valid','protect','strength'),
        (fixed,sliding,fold,residue,valid,protect,strength)))
    # No authorized surface = no change. Sliding takes priority over stationary dust.
    slide=np.asarray(sliding)
    seat=fixed*(1.-_s(slide,.015,.42))
    cloth=fold*(1.-np.maximum(fixed,slide))
    local=seat*dry*(.62+.38*residue)-slide*burnish+cloth*soft
    eligible=valid*(1.-protect)*_s(1.-a,.075,.795)
    support=np.broadcast_to(eligible*np.minimum(1.,np.abs(local)/.025),g.shape)
    peak=_lift(contact_lift)
    keep=_check(keep,'retention',0.,1.501)
    prior=eligible*local
    # Decouple the global gain from limiting so linear endpoint mixing in the
    # editable .blend and re-evaluating this function agree even at saturation.
    baseline=np.maximum(-g,np.minimum(prior,1.-g))
    extra=extra_roughness(g+baseline,profile,a,seat,slide,cloth,keep,valid,protect,peak)
    inc=np.where(prior>0,extra*_s(local,0.,.006),0.)
    delta=(baseline+inc)*strength
    support=np.maximum(support,np.minimum(1.,inc/CONTACT_LIFT))
    # Only constrain the new addend. Never clip or renormalize other layers.
    delta=np.minimum(np.maximum(delta,-g),1.-g)
    result=np.where((support>0)&(strength>0),g+delta,g).astype(np.result_type(g,np.float32))
    if result.shape!=g.shape:raise ValueError('Roughness layer changed surface dimensions')
    return Result(np.broadcast_to(a,g.shape),result,g.copy(),support,result-g)

def apply(ao, base_roughness, near, wide, *, profile='neutral', art=0., confidence=0.,
          fixed=0., sliding=0., fold=0., residue=0., valid=1., protect=0.,
          amount=1., strength=1., bits=8, contact_lift=CONTACT_LIFT, depth_gain=DEPTH_GAIN):
    """Default to sampling the same quantized R that a renderer reads. Both knobs are independent."""
    if bits not in (8,16,None):raise ValueError('Choose 8, 16 or None for floating point')
    shared=dict(profile=profile,fixed=fixed,sliding=sliding,fold=fold,valid=valid,protect=protect)
    final=grade(ao,near,wide,art=art,confidence=confidence,amount=amount,depth_gain=depth_gain,**shared)
    signal=final if bits is None else np.rint(final*((1<<bits)-1))/((1<<bits)-1)
    # Reuse the earlier dual-radius retention once, without re-applying
    # its previous deposits or feeding the modified G back into the old stack.
    n,w=np.asarray(near),np.asarray(wide)
    keep=retention(n,w)*_s(w,0.,.045)*_s(np.maximum(1.-n,1.-w),.002,.045)
    result=layer(base_roughness,signal,residue=residue,strength=strength,
                 contact_lift=contact_lift,keep=keep,**shared)
    return result._replace(ao=final)

def pack8(x):
    return np.rint(255.*np.clip(x,0,1)).astype(np.uint8)

def compose8(base_g, final_g, strength):
    """For an exported lossless pair, mix from pristine endpoints; never feed the result back."""
    if base_g.shape!=final_g.shape or base_g.dtype!=np.uint8 or final_g.dtype!=np.uint8:
        raise ValueError('Matched 8-bit maps required')
    strength=_check(strength,'strength')
    if strength.ndim:raise ValueError('Expected scalar strength')
    return np.rint(base_g.astype('f')+(final_g.astype('f')-base_g)*float(strength)).astype('u1')
