(function(root){
  'use strict';
  class TacticsSession {
    constructor(config,storage,key,now=()=>Date.now()){
      this.config=config;this.storage=storage;this.key=key;this.now=now;
      this.state={startedAt:now(),seen:[],done:0,solved:0,errors:0,streak:0,best_streak:0,counted:[],current:null,pending:null};
      try{const saved=JSON.parse(storage.getItem(key));if(saved&&saved.startedAt&&Array.isArray(saved.seen)&&Array.isArray(saved.counted))this.state=saved;}catch(_){}
      if(!this.state.key)this.state.key=root.crypto&&root.crypto.randomUUID?root.crypto.randomUUID().replace(/-/g,''):Array.from({length:32},()=>Math.floor(Math.random()*16).toString(16)).join('');
      this.save();
    }
    save(){try{this.storage.setItem(this.key,JSON.stringify(this.state));}catch(_){} }
    begin(puzzle){this.state.current=puzzle;if(!this.state.seen.includes(puzzle.id))this.state.seen.push(puzzle.id);this.save();}
    pending(payload){this.state.pending=payload;this.save();}
    saved(){this.state.pending=null;this.save();}
    sync(summary){if(!summary)return;Object.assign(this.state,{serverID:summary.id,done:summary.total,solved:summary.correct,errors:summary.errors,streak:summary.streak,best_streak:summary.best_streak,closed:summary.ended});this.save();}
    complete(puzzle,solved){if(this.state.counted.includes(puzzle.id))return;this.state.counted.push(puzzle.id);if(!this.state.serverToken){this.state.done++;this.state.solved+=Number(solved);this.state.errors=this.state.done-this.state.solved;this.state.streak=solved?this.state.streak+1:0;this.state.best_streak=Math.max(this.state.best_streak||0,this.state.streak);}this.state.current=null;this.save();}
    remaining(){return this.config&&this.config.minutes?Math.max(0,Math.ceil(this.config.minutes*60-(this.now()-this.state.startedAt)/1000)):null;}
    ended(){return !!this.state.closed || !!this.config&&(this.state.done>=this.config.count||this.remaining()===0);}
    reset(){try{this.storage.removeItem(this.key);}catch(_){} }
  }
  if(typeof module!=='undefined'&&module.exports)module.exports=TacticsSession;
  else root.TacticsSession=TacticsSession;
})(typeof window!=='undefined'?window:globalThis);
