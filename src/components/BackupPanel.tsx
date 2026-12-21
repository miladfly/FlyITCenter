import {useState} from 'react';
import {Download,Upload,ShieldCheck,KeyRound,FileLock2,TriangleAlert} from 'lucide-react';
import {api,csrf} from '../api';
import {Translate} from '../inventory';
export function BackupPanel({t}:{t:Translate}){
 const [account,setAccount]=useState(''),[password,setPassword]=useState(''),[repeat,setRepeat]=useState(''),[file,setFile]=useState<File|null>(null),[report,setReport]=useState<any>(null),[confirmation,setConfirmation]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 const action=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');setNotice('');try{await fn()}catch(e:any){setError(e.message)}finally{setBusy(false)}};
 const restore=async()=>{if(!file)return;const form=new FormData();form.set('file',file);form.set('accountPassword',account);form.set('backupPassword',password);if(report){form.set('fingerprint',report.fingerprint);form.set('confirm',confirmation)}const result=await api('/backup/restore','POST',form);setReport(result);setConfirmation('');if(result.restored){setAccount('');setPassword('');setRepeat('')}};
 if(report?.restored)return <section className="panel backup-panel"><ShieldCheck size={30}/><h2>{t('بازیابی انجام شد','Restore completed')}</h2><p>{t('همه نشست‌ها بسته شدند. با حسابی که در نسخهٔ پشتیبان وجود دارد دوباره وارد شوید.','All sessions were closed. Sign in with an account from the restored backup.')}</p><p>{t('نسخهٔ ایمنی پیش از بازیابی در پوشهٔ .local/backups سرور ذخیره شد؛ رمز آن همان رمز بک‌آپ انتخاب‌شده است.','The safety copy was saved under .local/backups on the server, encrypted with the password of the selected backup.')}</p><code>{report.safetyCopy}</code><button className="btn primary" onClick={()=>location.reload()}>{t('ورود مجدد','Sign in again')}</button></section>;
  const labels: Record<string, string> = {companies:t('شرکت‌ها','Companies'),roles:t('نقش‌ها','Roles'),users:t('کاربران','Users'),records:t('رکوردها','Records'),import_runs:t('گزارش ورود اکسل','Import reports'),audit:t('رویدادها','Audit events'),discovery_runs:t('دریافت‌های سوئیچ','Switch snapshots'),ssh_pins:t('کلیدهای SSH','SSH keys')};
  const ready = !!account && password.length >= 12;
  const exportBackup = async () => {
    const r = await fetch('/api/backup/export', {method:'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':csrf}, body:JSON.stringify({accountPassword:account, backupPassword:password})});
    if (!r.ok) { const data = await r.json(); throw Error(data.detail || 'Backup failed'); }
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement('a'); a.href = url;
    a.download = r.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1] || 'Fly-IT-Center.flybackup';
    a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    setAccount(''); setPassword(''); setRepeat('');
    setNotice(t('فایل پشتیبان برای دانلود آماده شد. رمز آن را جداگانه در جای امن نگه دارید.','Backup download started. Keep its password separately in a safe place.'));
  };
  return (
    <section className="panel backup-panel">
      <div className="backup-head">
        <span className="backup-icon"><ShieldCheck size={24}/></span>
        <div>
          <p>{t('نسخهٔ کامل همهٔ شرکت‌ها، کاربران، نقش‌ها، خزانه و گزارش‌ها؛ فایل با رمز مستقل شما رمزنگاری می‌شود. بدون این رمز امکان بازیابی وجود ندارد.','A full copy of all companies, users, roles, vault entries and reports, encrypted with your separate backup password. Keep this password: recovery requires it.')}</p>
        </div>
      </div>
      <fieldset disabled={busy} className="backup-fields">
        <div className="backup-step">
          <span className="step-number">1</span>
          <div>
            <h3>{t('تأیید هویت و رمز فایل','Confirm identity and file password')}</h3>
            <p className="muted">{t('برای هر دو کار لازم است. رمز فایل را جایی جدا از سرور نگه دارید.','Needed for both actions. Keep the file password somewhere other than this server.')}</p>
            <div className="backup-inputs">
              <label>{t('رمز حساب مدیر فعلی','Current administrator password')}<input type="password" autoComplete="current-password" value={account} onChange={e=>setAccount(e.target.value)} name="backupAccountPassword"/></label>
              <label>{t('رمز فایل پشتیبان — حداقل ۱۲ کاراکتر','Backup file password — at least 12 characters')}<input type="password" autoComplete="new-password" name="backupPassword" value={password} onChange={e=>{setPassword(e.target.value);setReport(null);setConfirmation('')}} minLength={12} maxLength={256}/></label>
            </div>
          </div>
        </div>
        <div className="backup-grid">
          <div className="backup-card">
            <span className="step-number">2</span>
            <Download size={22} className="card-icon"/>
            <h3>{t('ساخت نسخهٔ پشتیبان','Create a backup')}</h3>
            <p className="muted">{t('یک فایل رمزدار از همهٔ داده‌ها دانلود می‌شود.','Downloads one encrypted file with all data.')}</p>
            <label>{t('تکرار رمز فایل پشتیبان','Repeat backup password')}<input type="password" autoComplete="new-password" name="backupRepeat" value={repeat} onChange={e=>setRepeat(e.target.value)}/></label>
            {repeat && repeat !== password && <small className="field-hint error-text">{t('تکرار رمز یکسان نیست','Passwords do not match')}</small>}
            <button className="btn primary full" disabled={!ready || password !== repeat} onClick={() => action(exportBackup)}><Download size={18}/>{t('دانلود پشتیبان رمزدار','Download encrypted backup')}</button>
          </div>
          <div className="backup-card">
            <span className="step-number">2</span>
            <Upload size={22} className="card-icon"/>
            <h3>{t('بازیابی نسخهٔ پشتیبان','Restore a backup')}</h3>
            <p className="muted">{t('ابتدا محتوای فایل نمایش داده می‌شود؛ تا تأیید نکنید چیزی تغییر نمی‌کند.','You see the file contents first; nothing changes until you confirm.')}</p>
            <label className={'file-drop' + (file ? ' has-file' : '')}>
              <FileLock2 size={22}/>
              <span><b>{file ? file.name : t('انتخاب فایل پشتیبان','Choose a backup file')}</b><small dir="ltr">.flybackup · max 64 MB</small></span>
              <input type="file" name="backupFile" accept=".flybackup" className="visually-hidden" onChange={e=>{setFile(e.target.files?.[0]||null);setReport(null);setConfirmation('')}}/>
            </label>
            {report && <div className="backup-preview">
              <h3>{t('محتوای نسخهٔ پشتیبان','Backup contents')}</h3>
              <p className="muted">{new Date(report.createdAt).toLocaleString(t('fa-IR','en-GB'),{timeZone:'Asia/Tehran'})}</p>
              <div className="backup-counts">{Object.entries(report.counts).map(([key,n])=><span key={key}><b>{Number(n).toLocaleString(t('fa-IR','en-US'))}</b>{labels[key] || key}</span>)}</div>
              <p className="danger-note"><TriangleAlert size={16}/>{t('بازیابی تمام داده‌های فعلی را جایگزین می‌کند؛ ادغام نمی‌شود. پیش از جایگزینی، نسخهٔ ایمنی خودکار ذخیره می‌شود.','Restore replaces all current data; it does not merge. A safety copy is saved automatically first.')}</p>
              <label>{t('برای تأیید، RESTORE بنویسید','Type RESTORE to confirm')}<input name="restoreConfirm" value={confirmation} onChange={e=>setConfirmation(e.target.value)} autoComplete="off" dir="ltr" placeholder="RESTORE"/></label>
            </div>}
            <button className={'btn full ' + (report ? 'danger' : '')} disabled={!file || !ready || (!!report && confirmation !== 'RESTORE')} onClick={() => action(restore)}>{report ? <TriangleAlert size={18}/> : <KeyRound size={18}/>}{report ? t('جایگزینی داده‌ها و بازیابی','Replace data & restore') : t('بررسی فایل پشتیبان','Review backup file')}</button>
          </div>
        </div>
      </fieldset>
      {busy && <p role="status" className="info-banner">{t('در حال پردازش؛ پنجره را نبندید…','Processing; keep this window open…')}</p>}
      {error && <p role="alert" className="error">{error}</p>}
      {notice && <p role="status" className="info-banner">{notice}</p>}
    </section>
  );
}
