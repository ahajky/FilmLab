"""Create separate-scale trace plots without altering historical batch artifacts."""
import sys,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main(destination,*roots):
    dest=Path(destination);dest.mkdir(parents=True,exist_ok=False)
    for root in map(Path,roots):
        for path in root.rglob('map.json'):
            m=json.loads(path.read_text());trace=m.get('trace')
            if not trace: continue
            keys=['sw2_squared','update_rms','source_rms'] if m['method']=='idt' else ['style','identity','smooth','total']
            fig,axes=plt.subplots(len(keys),1,figsize=(7,2*len(keys)),sharex=True)
            for ax,key in zip(axes,keys):ax.plot([t.get('iteration',t.get('step')) for t in trace],[t[key] for t in trace]);ax.set_ylabel(key);ax.grid(alpha=.2)
            axes[-1].set_xlabel('Iteration');fig.tight_layout()
            out=dest/root.name/path.parent.relative_to(root);out.mkdir(parents=True)
            fig.savefig(out/'separate-curves.png');plt.close(fig)
if __name__=='__main__':main(*sys.argv[1:])
