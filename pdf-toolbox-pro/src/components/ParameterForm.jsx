export default function ParameterForm({ params, values, onChange }) {
  return (
    <div style={{display:'flex',flexDirection:'column',gap:12,padding:'20px',background:'var(--parchment)',borderRadius:12,animation:'scaleIn 0.3s var(--ease-out)'}}>
      {params.map(p=>(
        <div key={p.n} style={{display:'flex',alignItems:'center',gap:12}}>
          <label style={{fontSize:13,color:'var(--ink-48)',minWidth:80,fontFamily:'var(--font-text)'}}>{p.l}</label>
          {p.t==='select'?(
            <select value={values[p.n]||p.d} onChange={e=>onChange({...values,[p.n]:e.target.value})} style={{flex:1,padding:'8px 12px',border:'1px solid var(--hairline)',borderRadius:8,fontSize:14,fontFamily:'var(--font-text)',color:'var(--ink)',background:'var(--canvas)',outline:'none',transition:'border 0.2s'}}>
              {p.o.map(o=><option key={o} value={o}>{o}</option>)}
            </select>
          ):p.t==='color'?(
            <input type="color" value={values[p.n]||p.d} onChange={e=>onChange({...values,[p.n]:e.target.value})} style={{width:36,height:36,border:'1px solid var(--hairline)',borderRadius:6,cursor:'pointer',padding:2}} />
          ):(
            <input type={p.t} value={values[p.n]??p.d??''} onChange={e=>onChange({...values,[p.n]:e.target.value})} placeholder={p.l} style={{flex:1,padding:'8px 12px',border:'1px solid var(--hairline)',borderRadius:8,fontSize:14,fontFamily:'var(--font-text)',color:'var(--ink)',background:'var(--canvas)',outline:'none',transition:'border 0.2s'}} />
          )}
        </div>
      ))}
    </div>
  );
}