using System.Windows.Automation;
using System;
using System.Diagnostics;
using System.Text;
using System.Threading;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Reflection;
[assembly: AssemblyTitle("Sky Listener")]
[assembly: AssemblyDescription("Sky Listener - voz e janela do Skydive")]
[assembly: AssemblyProduct("Sky Listener")]
class SkyListener {
 [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w,out int p);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr w,StringBuilder s,int n);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr w,StringBuilder s,int n);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)] static extern int GetPackageFamilyName(IntPtr p,ref int n,StringBuilder s);
 [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
 [DllImport("user32.dll")] static extern uint SendInput(uint n,Key[] data,int size);
 [StructLayout(LayoutKind.Explicit,Size=40)]
 struct Key {
  [FieldOffset(0)] public uint type;
  [FieldOffset(8)] public ushort vk;
  [FieldOffset(10)] public ushort scan;
  [FieldOffset(12)] public uint flags;
  public Key(ushort k,ushort sc,uint f):this(){type=1;vk=k;scan=sc;flags=f;}
 }
 [DllImport("user32.dll")] static extern bool ShowWindowAsync(IntPtr h,int n);
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 delegate bool WindowVisitor(IntPtr h,IntPtr data);
 [DllImport("user32.dll")] static extern bool EnumWindows(WindowVisitor callback,IntPtr data);
 static IntPtr Target(IntPtr w){
  int pid;
  if(w==IntPtr.Zero||GetWindowThreadProcessId(w,out pid)==0)return IntPtr.Zero;
  var s=new StringBuilder(256);
  if(GetWindowText(w,s,256)==0||s.ToString()!="Skydive")return IntPtr.Zero;
  if(GetClassName(w,s,256)==0||s.ToString()!="WinUIDesktopWin32WindowClass")return IntPtr.Zero;
  using(var p=Process.GetProcessById(pid)){
   int len=256;
   if(p.ProcessName!="Skydive"||GetPackageFamilyName(p.Handle,ref len,s)!=0||s.ToString()!="OpenAI.Codex_2p2nqsd0c76g0")return IntPtr.Zero;
   return w;
  }
 }
 // Only the packaged Skydive composer, never the ChatGPT main window.
 static bool WindowAction(bool hideWindow){
  IntPtr found=IntPtr.Zero;
  int count=0;
  EnumWindows(delegate(IntPtr w,IntPtr unused){
   try {
    if(IsWindowVisible(w) && IsIconic(w)!=hideWindow && Target(w)!=IntPtr.Zero){
      found=w; count++;
    }
   } catch(Exception) {}
   return true;
  },IntPtr.Zero);
  if(count!=1 || Target(found)!=found || IsIconic(found)==hideWindow)return false;
  if(!hideWindow)return ShowWindowAsync(found,9);
  // The transparent input overlay and the editor are separate top-level
  // windows. Minimizing the WinUI host alone leaves an invisible hit target.
  int pid;
  GetWindowThreadProcessId(found,out pid);
  var overlays=new System.Collections.Generic.List<IntPtr>();
  EnumWindows(delegate(IntPtr w,IntPtr unused){
   int other;
   var cls=new StringBuilder(128);
   GetWindowThreadProcessId(w,out other);
   if(other==pid && IsWindowVisible(w) && GetClassName(w,cls,128)>0
      && cls.ToString()=="OpenAI.Skydive.Overlay")overlays.Add(w);
   return true;
  },IntPtr.Zero);
  if(overlays.Count>1 || Target(found)!=found)return false;
  if(!ShowWindowAsync(found,0))return false;
  foreach(var w in overlays){
   int other;
   var cls=new StringBuilder(128);
   GetWindowThreadProcessId(w,out other);
   if(other==pid && GetClassName(w,cls,128)>0 && cls.ToString()=="OpenAI.Skydive.Overlay")
       ShowWindowAsync(w,0);
  }
  return true;
 }
 // Match a voice-specific control in the authenticated process, never "Stop Skydive".
 static bool InvokeVoiceButton(IntPtr w,int pid,bool expand){
  try{
   var root=AutomationElement.FromHandle(w);
   var controls=root.FindAll(TreeScope.Descendants,
     new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button));
   foreach(AutomationElement b in controls){
    var info=b.Current;
    if(info.ProcessId!=pid||!info.IsEnabled||info.IsOffscreen)continue;
    string text=info.Name??"";
    bool match=expand ? (text=="Expand voice input"||text=="Expandir entrada de voz")
                      : (text=="Mute microphone"||text=="Stop Voice"||text=="Silenciar microfone"||text=="Desativar microfone");
    object op;
    if(match && b.TryGetCurrentPattern(InvokePattern.Pattern,out op)){
      ((InvokePattern)op).Invoke();return true;
    }
   }
  }catch(Exception){}
  return false;
 }
 static bool VoiceAction(){
  IntPtr main=IntPtr.Zero;int count=0;
  EnumWindows(delegate(IntPtr w,IntPtr x){
   try{if(IsWindowVisible(w)&&!IsIconic(w)&&Target(w)!=IntPtr.Zero){main=w;count++;}}catch(Exception){}
   return true;
  },IntPtr.Zero);
  if(count!=1||Target(main)!=main)return false;
  int pid;GetWindowThreadProcessId(main,out pid);
  var hosts=new System.Collections.Generic.List<IntPtr>();
  EnumWindows(delegate(IntPtr w,IntPtr x){
   var cls=new StringBuilder(128);int other;GetWindowThreadProcessId(w,out other);
   if(other==pid && IsWindowVisible(w)&&GetClassName(w,cls,128)>0 &&
      cls.ToString()=="WinUIDesktopWin32WindowClass")hosts.Add(w);
   return true;
  },IntPtr.Zero);
  foreach(var w in hosts)if(InvokeVoiceButton(w,pid,false))return true;
  foreach(var w in hosts)if(InvokeVoiceButton(w,pid,true))return true;
  return false;
 }

 static bool Send(){
  var w=Target(GetForegroundWindow());if(w==IntPtr.Zero)return false;
  foreach(int k in new int[]{16,17,18,91,92,68})if(GetAsyncKeyState(k)<0)return false;
  var keys=new Key[]{new Key(17,29,0),new Key(68,32,0),new Key(68,32,2),new Key(17,29,2)};
  return GetForegroundWindow()==w && SendInput(4,keys,40)==4;
 }
 static int Main(string[] args){
  try {
   if(args.Length==1 && args[0]=="check")return Target(GetForegroundWindow())==IntPtr.Zero?2:0;
   if(args.Length!=2 || !new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator))return 3;
   var id=Guid.ParseExact(args[1],"N");
   string name=@"Local\SkyListener-"+id.ToString("N");
   using(var owner=Process.GetProcessById(int.Parse(args[0])))
   using(var ready=EventWaitHandle.OpenExisting(name+"-ready"))
   using(var signal=EventWaitHandle.OpenExisting(name+"-call"))
   using(var hide=EventWaitHandle.OpenExisting(name+"-hide"))
   using(var restore=EventWaitHandle.OpenExisting(name+"-restore"))
   using(var voice=EventWaitHandle.OpenExisting(name+"-voice"))
   using(var ack=EventWaitHandle.OpenExisting(name+"-ack")){
    if(owner.SessionId!=Process.GetCurrentProcess().SessionId||owner.ProcessName!="pythonw")return 4;
    ready.Set();
    var timer=Stopwatch.StartNew(); long last=-10000;
    var events=new WaitHandle[]{signal,hide,restore,voice};
    while(!owner.HasExited){
     int choice=WaitHandle.WaitAny(events,750);
     if(choice==WaitHandle.WaitTimeout||owner.HasExited)continue;
     try {
      if(choice==0){
       if(timer.ElapsedMilliseconds-last<650)continue;
       last=timer.ElapsedMilliseconds;
       if(Send())ack.Set();
      } else if(choice==3){if(VoiceAction())ack.Set();}
      else if(WindowAction(choice==1))ack.Set();
     }catch(Exception){}
    }
   }
   return 0;
  }catch(Exception){return 1;}
 }
}
