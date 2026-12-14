const { app, BrowserWindow, session, systemPreferences, Menu, desktopCapturer, ipcMain } = require('electron');
const { spawn } = require('child_process');
const path = require('path'), http = require('http');
const PORT = 8765, ROOT = require('fs').existsSync(path.join(__dirname, '..', 'server.py')) ? path.join(__dirname, '..') : path.join(require('os').homedir(), 'claude-live-cam');
const mock = process.argv.includes('--mock');
let server, win;
function up(cb, n = 0) {
  http.get(`http://127.0.0.1:${PORT}/`, () => cb()).on('error', () => n < 50 ? setTimeout(() => up(cb, n + 1), 200) : cb());
}
if (process.env.LIVECAM_FAKEAUDIO) { app.commandLine.appendSwitch('use-fake-device-for-media-stream'); app.commandLine.appendSwitch('use-fake-ui-for-media-stream'); app.commandLine.appendSwitch('use-file-for-fake-audio-capture', process.env.LIVECAM_FAKEAUDIO); }
app.setName('Claude Live Cam');
app.whenReady().then(async () => {
  server = spawn('python3', ['server.py', '--port', String(PORT), ...(mock ? ['--mock'] : [])], { cwd: ROOT, env: process.env, stdio: 'inherit' });
  if (process.platform === 'darwin') { try { await systemPreferences.askForMediaAccess('camera'); await systemPreferences.askForMediaAccess('microphone'); } catch (e) {} }
  session.defaultSession.setPermissionRequestHandler((_, p, cb) => cb(['media', 'microphone', 'camera', 'audioCapture', 'videoCapture'].includes(p)));
  Menu.setApplicationMenu(Menu.buildFromTemplate([{ role: 'appMenu' }, { role: 'editMenu' }, { role: 'windowMenu' }]));
  // Screen sharing: hand the main display to getDisplayMedia (no picker). Needs macOS Screen Recording permission.
  session.defaultSession.setDisplayMediaRequestHandler((_, cb) => {
    desktopCapturer.getSources({ types: ['screen'] }).then(s => s.length ? cb({ video: s[0] }) : cb({})).catch(() => cb({}));
  });
  win = new BrowserWindow({ width: 1000, height: 760, title: 'Claude Live Cam', backgroundColor: '#111', webPreferences: { backgroundThrottling: false, preload: path.join(__dirname, 'preload.js') } });
  // While sharing the screen, hide this window from the capture so Claude doesn't see itself.
  ipcMain.on('clc-hide-from-capture', (_, on) => { try { win.setContentProtection(!!on); } catch (e) {} });
  ipcMain.handle('clc-screen-status', () => systemPreferences.getMediaAccessStatus('screen'));
  ipcMain.on('clc-open-screen-pane', () => require('electron').shell.openExternal('x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture'));
  up(() => win.loadURL(`http://127.0.0.1:${PORT}/`));
  if (process.env.LIVECAM_LOCALTEST) win.webContents.on('did-finish-load', () => setTimeout(() => win.webContents.executeJavaScript(
    `new Promise(r=>{const s=new LocalSR();s.continuous=true;s.onresult=e=>{r('heard:'+e.results[e.results.length-1][0].transcript);s.abort()};s.onerror=e=>r('error:'+e.error);s.start();setTimeout(()=>r('timeout'),25000)})`
  ).then(v => { console.log('LOCAL:', v, '| UA electron:', /Electron\//.test('x')); app.quit(); }), 1500));
if (process.env.LIVECAM_SPEECHTEST) win.webContents.on('did-finish-load', () => setTimeout(() => win.webContents.executeJavaScript(
    `new Promise(r=>{const S=window.SpeechRecognition||window.webkitSpeechRecognition;if(!S)return r('no API');const s=new S();s.onerror=e=>r('error:'+e.error);s.onstart=()=>setTimeout(()=>r('started-ok'),4000);s.start();})`
  ).then(v => { console.log('SPEECH:', v); app.quit(); }), 1500));
});
app.on('window-all-closed', () => app.quit());
app.on('will-quit', () => { try { server.kill(); } catch (e) {} });
