# AgenticLAT copy of the PI's earlier code (PI rule: port by import or byte copy, never re-type).
# SOURCE: the PI's earlier analysis tools (profile_grid.py); md5 72671d4179f2d0daf666eb663f5fef5f of the original
# SOURCE MD5: 72671d4179f2d0daf666eb663f5fef5f (SHA256 41aac7fa948c5ad2cee32c4ad27f8609cb4fee47be4baa6daca4bed683b343cc)
# Everything below this header is lines 4-95 of the source, byte for byte (MD5 99b38ff91e8be79ebf99e4c850ea2e22).
# Lines 1-3 of the source are a comment recording its own earlier port source (29 Oct 2026); line 1 names a burst
# listed in notes/release_forbidden.txt, so these three comment lines are not copied. No code line is changed.
# Called by agenticlat.localize.profile_grid_map, which holds the interface glue (tests/test_dec5b_round.py).
"""Native TsMap scan with the imported project's GRB spectrum/bounds.

The stock TsMap.cxx hardcodes a 1e-6 /cm2/s/MeV ceiling at 100 MeV;
this burst's bright window requires ~5e-6. Keep its algorithm (free-null
fit, moving point source, nuisance refits, 2 log-likelihood difference),
but use the project's already fitted GRB XML. Each worker owns one native
observation. No approximate PSF, exposure, or hand-coded likelihood.
"""
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import time

STATE=None


def initialize(config):
    global STATE
    from UnbinnedAnalysis import UnbinnedObs,UnbinnedAnalysis
    import pyLikelihood as pl
    obs=UnbinnedObs(config['ev'],config['sc'],expMap=config['emp'],expCube=config['ltc'],irfs=config['irf'])
    like=UnbinnedAnalysis(obs,srcModel=config['model'],optimizer='NewMinuit')
    src=pl.PointSource_cast(like.deleteSource('GRB'))
    opt=pl.NewMinuit(like.logLike)
    like.optimize(verbosity=0,tol=1e-6,optObject=opt)
    assert opt.getRetCode()==0,opt.getRetCode()
    null=float(like.logLike.value())
    STATE=(like,src,null,pl)


def row(task):
    iy,points=task
    like,src,null,pl=STATE
    values=[];codes=[];pars=[]
    for ra,dec in points:
        src.setDir(float(ra),float(dec),True,False)
        like.addSource(src)
        opt=pl.NewMinuit(like.logLike)
        like.optimize(verbosity=0,tol=1e-5,optObject=opt)
        code=int(opt.getRetCode())
        if code!=0:
            like.fit(verbosity=0,tol=1e-6,covar=False,optObject=opt)
            code=int(opt.getRetCode())
        if code!=0:raise RuntimeError(f'Grid optimizer failed at {ra},{dec}: {code}')
        value=2*(float(like.logLike.value())-null)
        spectrum=like['GRB'].funcs['Spectrum']
        pref=spectrum.getParam('Prefactor');idx=spectrum.getParam('Index')
        assert pref.getBounds()[0]<pref.getValue()<pref.getBounds()[1]
        assert idx.getBounds()[0]<idx.getValue()<idx.getBounds()[1]
        pars.append([float(pref.getValue()*pref.getScale()),float(idx.getValue()*idx.getScale())])
        values.append(value);codes.append(code)
        src=pl.PointSource_cast(like.deleteSource('GRB'))
    return iy,values,codes,pars,null


def run_map(evfile,scfile,ltcube,expmap,srcmdl,out,ra,dec,side=2.,binsz=.1):
    import numpy as np
    from astropy.io import fits
    from astropy.wcs import WCS
    import localize_validated as lv
    start=time.monotonic()
    # Odd grids put the refinement seed on an actual pixel.
    n=int(round(side/binsz))
    if n%2==0:n+=1
    w=WCS(naxis=2)
    w.wcs.ctype=['RA---AIT','DEC--AIT'];w.wcs.crval=[ra,dec]
    w.wcs.crpix=[(n+1)/2,(n+1)/2];w.wcs.cdelt=[-binsz,binsz]
    w.wcs.radesys='FK5';w.wcs.equinox=2000.
    yy,xx=np.indices((n,n));ras,decs=w.all_pix2world(xx,yy,0)
    conf=dict(ev=str(evfile),sc=str(scfile),ltc=str(ltcube),emp=str(expmap),irf=lv.IRF,
              model=str(Path(srcmdl).parent/'model_fitted.xml'))
    tasks=[(j,list(zip(ras[j],decs[j]))) for j in range(n)]
    ts=np.full((n,n),np.nan);status=np.full((n,n),-1,dtype=np.int16)
    pars=np.zeros((n,n,2));nulls=[]
    with ProcessPoolExecutor(max_workers=4,mp_context=multiprocessing.get_context('spawn'),
                             initializer=initialize,initargs=(conf,)) as pool:
        for j,vals,codes,ps,null in pool.map(row,tasks):
            ts[j]=vals;status[j]=codes;pars[j]=ps;nulls.append(null)
            if j%5==0 or j==n-1:print(f'{Path(out).name}: {j+1}/{n} rows, elapsed {time.monotonic()-start:.1f}s',flush=True)
    assert np.all(np.isfinite(ts)) and np.all(status==0)
    assert max(nulls)-min(nulls)<1e-6
    h=w.to_header();h['IRFS']=lv.IRF;h['METHOD']='native profile';h['NWORKER']=4
    h['COMMENT']='Project GRB model, native pyLikelihood; avoids stock gttsmap flux ceiling.'
    fits.HDUList([fits.PrimaryHDU(ts,header=h),fits.ImageHDU(status,name='FIT_STATUS'),
                  fits.ImageHDU(pars[:,:,0],name='PREF_1GEV'),fits.ImageHDU(pars[:,:,1],name='INDEX')]).writeto(out,overwrite=False)
    with open(str(out)+'.json','x') as f:
        json.dump(dict(config=conf,n=n,binsz=binsz,center=[ra,dec],null_log_likelihood=nulls[0],
                       tolerance=1e-5,workers=4,wall_time_s=time.monotonic()-start),f,indent=2)
    j,i=np.unravel_index(ts.argmax(),ts.shape)
    rp,dp=[float(v) for v in w.all_pix2world(i,j,0)]
    return rp,dp,float(ts.max())
