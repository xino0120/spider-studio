"""Show the original page in a separate local browser with a visual overlay."""

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

RIG = Path(__file__).with_name("spider.js").read_text(encoding="utf-8")
OVERLAY_BODY = r"""(options, createSpiderRig) => {
  const {keyword, speed=1, theme='scarlet'} = typeof options === 'string' ? {keyword:options} : options;
  const host = document.createElement('div');
  host.id = 'spider-studio-overlay';
  const shadow = host.attachShadow({mode:'open'});
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(`
    :host { position:fixed !important; inset:0 !important; display:block !important;
      pointer-events:none !important; z-index:2147483647 !important; }
    .marks,.spider { position:absolute; inset:0 auto auto 0; will-change:transform; }
    .spider { width:clamp(120px,27vw,245px); height:auto; overflow:visible; pointer-events:none; }
    .mark { position:absolute; border:1px solid var(--accent); border-radius:3px; box-shadow:0 0 0 1px #fff8; }
    .controls { position:absolute; top:16px; right:18px; display:flex; align-items:center; gap:8px;
      pointer-events:auto; padding:6px; border:1px solid #632026; background:#0b0b0b; border-radius:8px; }
    button,select { border:1px solid #a02530; background:#111; color:#f7eeee; border-radius:5px;
      padding:7px 10px; font:14px system-ui; cursor:pointer; }
    button:focus-visible,select:focus-visible { outline:2px solid #E51229; outline-offset:2px; }
    button:disabled { cursor:default; opacity:.72; }
  `);
  shadow.adoptedStyleSheets = [sheet];
  shadow.innerHTML = `
    <div class="marks"></div><div class="controls">
      <select aria-label="爬行速度"><option value="0.6">0.6×</option><option value="1">1×</option><option value="1.5">1.5×</option><option value="2">2×</option></select>
      <button type="button">停止采集</button>
    </div>
    <svg class="spider" aria-hidden="true"></svg>
    <svg width="0" height="0"><path class="route"/><path class="measure"/></svg>`;
  document.documentElement.append(host);

  const pattern = new RegExp(keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'giu');
  const content = document.querySelector('main, article, [role=main]') || document.body;
  const walker = document.createTreeWalker(content, NodeFilter.SHOW_TEXT);
  const words = [];
  let top=Infinity, bottom=0, left=Infinity, right=0;
  const initialX=scrollX, initialY=scrollY;
  for(let node; (node=walker.nextNode());) {
    const el=node.parentElement;
    if(!node.data.trim() || !el || el.closest('script,style,noscript,nav,button,textarea,select,[hidden]')
      || getComputedStyle(el).visibility !== 'visible') continue;
    const split=new Range();
    split.selectNodeContents(node);
    const box=split.getBoundingClientRect();
    if(!box.width || !box.height) continue;
    top=Math.min(top,box.top+initialY);
    bottom=Math.max(bottom,box.bottom+initialY);
    left=Math.min(left,box.left+initialX);
    right=Math.max(right,box.right+initialX);
    for(const match of node.data.matchAll(pattern)) {
      if(words.length===100) break;
      split.setStart(node,match.index);
      split.setEnd(node,match.index+match[0].length);
      const rect=split.getBoundingClientRect();
      if(!rect.width || !rect.height) continue;
      words.push({x:rect.left+initialX+rect.width/2,y:rect.top+initialY+rect.height/2,range:split.cloneRange(),
        tag:el.tagName.toLowerCase(),
        text:node.data.slice(Math.max(0,match.index-120),match.index+280).trim().replace(/\s+/g,' ')});
    }
  }

  const layer=shadow.querySelector('.marks'), spider=shadow.querySelector('.spider');
  const marked=[];
  function positionMarks(){
    const boxes=marked.map(hit=>[...hit.range.getClientRects()].filter(r=>r.width&&r.height));
    marked.forEach((hit,i)=>{
      while(hit.markers.length>boxes[i].length) hit.markers.pop().remove();
      boxes[i].forEach((rect,j)=>{
        let marker=hit.markers[j];
        if(!marker){
          marker=document.createElement('div');
          marker.className='mark';
          hit.markers.push(marker);
          layer.append(marker);
        }
        marker.style.cssText=`left:${rect.left-2}px;top:${rect.top-1}px;width:${rect.width+2}px;height:${rect.height}px`;
      });
    });
  }
  window.addEventListener('scroll',positionMarks,{passive:true});
  window.addEventListener('resize',positionMarks);
  new ResizeObserver(positionMarks).observe(content);
  const button=shadow.querySelector('button'), route=shadow.querySelector('.route');
  const speedControl=shadow.querySelector('select');
  speedControl.value=String(speed);
  const rig=createSpiderRig(spider,theme);
  host.style.setProperty('--accent',spider.style.getPropertyValue('--accent'));
  let multiplier=Number(speedControl.value) || 1;
  function updateSpeed(){
    multiplier=Number(speedControl.value) || 1;
  }
  speedControl.addEventListener('change',updateSpeed);
  updateSpeed();
  let spiderWidth=spider.getBoundingClientRect().width;
  const resize=new ResizeObserver(([entry])=>{spiderWidth=entry.contentRect.width;});
  resize.observe(spider);
  const measure=shadow.querySelector('.measure');
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  function setMotion(){spider.style.visibility=motion.matches?'hidden':'visible';}
  motion.addEventListener('change',setMotion);
  setMotion();
  const results=[], seen=new Set();
  const state={results,done:false,stopped:false,title:document.title};
  let stepId;
  state.stop=(cutoff=Date.now())=>{
    if(state.done) return;
    state.stopped=true;
    state.cutoff=cutoff;
    finish(true);
  };
  Object.defineProperty(host,'crawlState',{value:state});
  function finish(stopped) {
    cancelAnimationFrame(stepId);
    state.done=true;
    button.disabled=true;
    speedControl.disabled=true;
    button.textContent=stopped?'已停止':'本页完成';
    resize.disconnect();
    motion.removeEventListener('change',setMotion);
  }
  button.onclick=()=>state.stop();
  if(!Number.isFinite(top)){
    spider.style.visibility='hidden';
    finish(false);
    return;
  }

  left=Math.max(38,left);
  right=Math.max(left+25,Math.min(innerWidth+initialX-38,right));
  const rows=[];
  for(let y=top; y<bottom; y+=550) rows.push({y,hits:[]});
  rows.push({y:Math.max(top+30,bottom),hits:[]});
  for(const word of words.sort((a,b)=>a.y-b.y||a.x-b.x)){
    let row=rows.find(r=>Math.abs(r.y-word.y)<14);
    if(!row){row={y:word.y,hits:[]};rows.push(row);}
    row.hits.push(word);
  }
  rows.sort((a,b)=>a.y-b.y);
  const schedule=[];
  let path='M '+left+' '+rows[0].y, total=0;
  for(const [i,row] of rows.entries()){
    if(i){
      const previous=rows[i-1].y;
      const bridge=' C '+right+' '+(previous+30)+','+left+' '+(row.y-30)+','+left+' '+row.y;
      measure.setAttribute('d','M '+right+' '+previous+bridge);
      total+=measure.getTotalLength();
      path+=bridge;
    }
    for(const hit of row.hits.sort((a,b)=>a.x-b.x)){
      schedule.push({...hit,at:total+Math.max(0,Math.min(right-left,hit.x-left))});
    }
    path+=' H '+right;
    total+=right-left;
  }
  route.setAttribute('d',path);
  const length=route.getTotalLength();
  let distance=0, cursor=0, previousTime, heading;
  function pose(at,travel,elapsed) {
    const point=route.getPointAtLength(at);
    const before=route.getPointAtLength(Math.max(0,at-8));
    const after=route.getPointAtLength(Math.min(length,at+8));
    const direction=Math.atan2(after.y-before.y,after.x-before.x);
    // Side-step along the text. Lean slightly as the path descends between lines.
    const lean=.16*Math.sin(direction);
    const reset=heading===undefined;
    if(reset) heading=lean;
    heading+=(lean-heading)*(1-Math.exp(-elapsed*multiplier/85));
    rig.draw({x:point.x,y:point.y,heading,direction,pixels:spiderWidth,travel,reset});
    return point;
  }
  function frame(time){
    if(state.done || !host.isConnected) return;
    const elapsed=previousTime===undefined?0:Math.min(34,time-previousTime);
    previousTime=time;
    const start=distance;
    distance=Math.min(length,start+elapsed*.65*multiplier);
    if(!motion.matches && spiderWidth>0) {
      // Keep foot transitions continuous even on narrow viewports at double speed.
      const count=Math.max(1,Math.ceil((distance-start)/(spiderWidth*.06)));
      const advance=(distance-start)/count;
      let point;
      for(let i=1;i<=count;i++) point=pose(start+i*advance,advance,elapsed/count);
      // Sticky navigation and late page layout can shift the entire article while scanning.
      const anchor=schedule[Math.min(cursor,schedule.length-1)];
      let offsetX=0,offsetY=0;
      if(anchor){
        const r=anchor.range.getBoundingClientRect();
        offsetX=r.left+r.width/2+scrollX-anchor.x;
        offsetY=r.top+r.height/2+scrollY-anchor.y;
      }
      const scroll=scrollY+(point.y+offsetY-innerHeight*.48-scrollY)*(1-Math.exp(-elapsed/86));
      window.scrollTo({top:scroll,behavior:'instant'});
      const halfHeight=spiderWidth*rig.height/rig.width/2;
      spider.style.transform=`translate3d(${point.x+offsetX-scrollX-spiderWidth/2}px,${point.y+offsetY-scrollY-halfHeight}px,0)`;
    } else {
      heading=undefined;
    }
    const now=Date.now();
    const countBefore=marked.length;
    while(cursor<schedule.length && schedule[cursor].at<=distance){
      const hit=schedule[cursor++];
      if(!seen.has(hit.text)){
        seen.add(hit.text);
        results.push({tag:hit.tag,text:hit.text,at:now});
      }
      marked.push({range:hit.range,markers:[]});
    }
    if(marked.length!==countBefore) positionMarks();
    if(distance>=length) finish(false);
    else stepId=requestAnimationFrame(frame);
  }
  stepId=requestAnimationFrame(frame);
}"""
OVERLAY = f"(options) => ({OVERLAY_BODY})(options, ({RIG.strip()}))"


def show(url, keyword, stop_file, speed, theme="scarlet"):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=False,
            args=["--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                  "--disable-backgrounding-occluded-windows"],
        )
        page = browser.new_page(no_viewport=True)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=20_000)
            if page.url.split("#", 1)[0] != url.split("#", 1)[0]:
                raise ValueError("原网页发生跳转，请填写最终公开地址。")
            page.evaluate(OVERLAY, {"keyword": keyword, "speed": speed, "theme": theme})
            progress = {"title": page.title(), "results": [], "stopped": True}
            while not page.is_closed():
                try:
                    if stop_file.is_file():
                        cutoff = int(stop_file.read_text(encoding="ascii"))
                        page.evaluate("(cutoff) => document.querySelector('#spider-studio-overlay').crawlState.stop(cutoff)", cutoff)
                    progress = page.evaluate("""() => {
                      const s = document.querySelector('#spider-studio-overlay').crawlState;
                      return {title:s.title, results:s.results, done:s.done, stopped:s.stopped};
                    }""")
                    if progress["done"]:
                        break
                    page.wait_for_timeout(80)
                except Error:
                    if page.is_closed():
                        break
                    raise
            if not progress.get("done"):
                progress["stopped"] = True
            print(json.dumps(progress, ensure_ascii=True), flush=True)
            while not page.is_closed():
                page.wait_for_timeout(500)
        except Error:
            if not page.is_closed():
                raise
        finally:
            browser.close()


if __name__ == "__main__":
    try:
        show(sys.argv[1], sys.argv[2], Path(sys.argv[3]), float(sys.argv[4]), sys.argv[5] if len(sys.argv)>5 else "scarlet")
    except (Error, OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=True), flush=True)
