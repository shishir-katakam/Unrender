// Run in Premiere Pro's ExtendScript host with the imported fixture active.
(function(){
 var s=app.project.activeSequence, clips=s.videoTracks[0].clips;
 var names=["camera003.mp4","camera001.mp4","camera002.mp4"], offsets=[12,36,24];
 function frames(time){return Math.round(time.seconds*24);}
 if(clips.numItems!==3)throw Error("Expected three shots");
 for(var i=0;i<3;i++){
  var c=clips[i];
  if(c.projectItem.isOffline()||c.projectItem.name!==names[i]||frames(c.start)!==i*72||frames(c.duration)!==72||frames(c.inPoint)!==offsets[i])throw Error("Check video clip "+(i+1));
 }
 if(frames(s.audioTracks[0].clips[0].duration)!==216)throw Error("Check audio");
 alert("PASS Premiere timeline ranges");
})();
