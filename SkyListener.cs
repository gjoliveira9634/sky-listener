using System;
using System.Diagnostics;
using System.Text;
using System.Threading;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Reflection;
[assembly: AssemblyTitle("Sky Listener")]
[assembly: AssemblyDescription("Sky Listener - Ctrl+D para Skydive")]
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
 static IntPtr Target(){
  IntPtr w=GetForegroundWindow();int pid;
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
 static bool Send(){
  var w=Target();if(w==IntPtr.Zero)return false;
  foreach(int k in new int[]{16,17,18,91,92,68})if(GetAsyncKeyState(k)<0)return false;
  var keys=new Key[]{new Key(17,29,0),new Key(68,32,0),new Key(68,32,2),new Key(17,29,2)};
  return GetForegroundWindow()==w && SendInput(4,keys,40)==4;
 }
 static int Main(string[] args){
  try {
   if(args.Length==1 && args[0]=="check")return Target()==IntPtr.Zero?2:0;
   if(args.Length!=2 || !new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator))return 3;
   var id=Guid.ParseExact(args[1],"N");
   string name=@"Local\SkyListener-"+id.ToString("N");
   using(var owner=Process.GetProcessById(int.Parse(args[0])))
   using(var ready=EventWaitHandle.OpenExisting(name+"-ready"))
   using(var signal=EventWaitHandle.OpenExisting(name+"-call"))
   using(var ack=EventWaitHandle.OpenExisting(name+"-ack")){
    if(owner.SessionId!=Process.GetCurrentProcess().SessionId||owner.ProcessName!="pythonw")return 4;
    ready.Set();
    var timer=Stopwatch.StartNew(); long last=-10000;
    while(!owner.HasExited){
     if(!signal.WaitOne(750)||owner.HasExited||timer.ElapsedMilliseconds-last<5000)continue;
     last=timer.ElapsedMilliseconds;
     try {if(Send())ack.Set();}catch(Exception){}
    }
   }
   return 0;
  }catch(Exception){return 1;}
 }
}
