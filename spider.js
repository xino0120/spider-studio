// All feet are stored in page coordinates. Only drawing projects them into the body frame.
function createSpiderRig(svg, theme='scarlet') {
  const tide=theme==='tide', orbit=theme==='orbit';
  const red=tide?'#21CBBF':orbit?'#B494FA':'#E51229';
  const ink=tide?'#123841':orbit?'#6863AC':'#090909';
  svg.replaceChildren();
  svg.style.opacity='.60';
  svg.style.filter='drop-shadow(0 0 1px '+red+')';
  svg.style.setProperty('--accent',red);
  const width = 260, height = 228;
  svg.setAttribute('viewBox', '-130 -114 260 228');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  function element(parent, tag, attrs = {}) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    parent.append(node);
    return node;
  }
  const frame = element(svg, 'g');
  let accent=red;
  if(orbit){
    const gradient=element(element(svg,'defs'),'linearGradient',{id:'spider-nebula',gradientUnits:'userSpaceOnUse',x1:-100,y1:-40,x2:100,y2:40});
    for(const [offset,color] of [['0%','#66CFFF'],['45%','#AD86FF'],['78%','#EAA3DF'],['100%','#91BEFF']]){
      element(gradient,'stop',{offset,'stop-color':color});
    }
    accent='url(#spider-nebula)';
  }
  const legs = [];
  // Root, high joint, ankle, toe. The front and rear pairs reach along the body axis.
  const shapes = tide ? [
    [[4,-9],[30,-52],[76,-43],[112,-24]],
    [[7,-5],[39,-30],[91,-17],[118,4]],
    [[7,0],[46,-2],[86,10],[110,32]],
    [[4,4],[32,20],[68,38],[86,63]]
  ] : orbit ? [
    [[4,-9],[21,-28],[16,-63],[36,-91]],
    [[7,-6],[39,-29],[76,-53],[98,-43]],
    [[7,0],[42,24],[77,48],[101,35]],
    [[4,4],[20,28],[15,61],[37,88]]
  ] : [
    [[5,-10],[34,-41],[70,-49],[89,-73]],
    [[7,-7],[46,-25],[85,-23],[113,-40]],
    [[7,-2],[46,12],[86,11],[114,30]],
    [[5,1],[34,30],[68,39],[90,65]]
  ];
  for (const side of [-1,1]) {
    shapes.forEach((shape, index) => {
      const [root, joint, ankle, toe] = shape.map(([x,y]) => ({x:x*side,y}));
      const group = element(frame, 'g', {class:'leg'});
      const paths = [2.3,1.65,1.15].map((weight,i) =>
        element(group, 'path', {stroke:orbit ? accent : i===1 ? red : ink, 'stroke-width':weight}));
      if(orbit) element(group,'circle',{r:2.5,stroke:accent,'stroke-width':1.2});
      legs.push({root,joint,ankle,toe,side,group,paths,
        offset:((index+(side===1 ? 1 : 0))%2)*0.5 + index*0.017});
    });
  }
  function outline(d, stroke, weight) {
    element(frame,'path',{d,stroke,'stroke-width':weight});
  }
  if(tide){
    outline('M0 -18 Q12 -7 0 1 Q-12 -7 0 -18Z',ink,2);
    outline('M0 2 Q12 9 0 29 Q-12 9 0 2Z M-2 11 Q0 14 2 11',red,1.8);
  } else if(orbit){
    outline('M0 -20 L8 -10 L0 -1 L-8 -10Z',ink,2);
    outline('M0 -2 Q3 10 16 13 Q3 16 0 33 Q-3 16 -16 13 Q-3 10 0 -2Z',accent,2.2);
  } else {
    outline('M-3 -17 H3 L7 -12 V-5 L3 -1 H-3 L-7 -5 V-12 Z', ink, 2);
    outline('M-3 3 H3 L7 9 L5 23 L0 32 L-5 23 L-7 9 Z', red, 1.8);
    outline('M-2 -11 H2 M0 10 V17', red, 1.4);
  }
  let cycle = 0, lastWidth;
  function draw({x=0,y=0,heading=0,direction=0,pixels=width,travel=0,reset=false} = {}) {
    const scale = pixels/width, cos = Math.cos(heading), sin = Math.sin(heading);
    function world(a,b) { return {x:x+scale*(cos*a-sin*b), y:y+scale*(sin*a+cos*b)}; }
    function local(p) {
      const dx=(p.x-x)/scale, dy=(p.y-y)/scale;
      return {x:dx*cos+dy*sin, y:-dx*sin+dy*cos};
    }
    const stride=96, stance=0.58;
    cycle += travel/(scale*stride);
    frame.setAttribute('transform','rotate('+heading*180/Math.PI+')');
    for (const leg of legs) {
      const phase=(cycle+leg.offset)%1, swing=phase>=stance;
      const {root,joint,ankle,toe,side}=leg;
      if (lastWidth!==pixels || reset) {
        leg.foot=world(toe.x,toe.y);
        leg.swing=false;
      }
      let lift=0;
      if (swing) {
        if (!leg.swing) {
          leg.from=leg.foot;
          const reach=stride*(1-phase+stance/2);
          leg.to=world(toe.x+Math.cos(direction-heading)*reach,
                       toe.y+Math.sin(direction-heading)*reach);
          leg.startPhase=phase;
        }
        const u=(phase-leg.startPhase)/(1-leg.startPhase);
        const t=u*u*(3-2*u);
        lift=Math.sin(Math.PI*u);
        const arc=side*9*scale*lift;
        leg.foot={x:leg.from.x+(leg.to.x-leg.from.x)*t+cos*arc,
                  y:leg.from.y+(leg.to.y-leg.from.y)*t+sin*arc};
      } else if (leg.swing) {
        leg.foot=leg.to;
      }
      leg.swing=swing;
      leg.group.dataset.gait=swing?'swing':'stance';
      const tip=local(leg.foot), dx=tip.x-toe.x, dy=tip.y-toe.y;
      const knee={x:joint.x+dx*.28+side*4*lift,y:joint.y+dy*.30-3*lift};
      const hock={x:ankle.x+dx*.62+side*3*lift,y:ankle.y+dy*.70};
      if(orbit){
        const points=[root,knee,hock,tip];
        leg.paths.forEach((path,i)=>path.setAttribute('d',`M${points[i].x} ${points[i].y} L${points[i+1].x} ${points[i+1].y}`));
        leg.group.lastElementChild.setAttribute('cx',hock.x);
        leg.group.lastElementChild.setAttribute('cy',hock.y);
        continue;
      }
      if(tide){
        const bend=side*13;
        leg.paths[0].setAttribute('d',`M${root.x} ${root.y} C${root.x+bend} ${root.y} ${knee.x-bend} ${knee.y} ${knee.x} ${knee.y}`);
        leg.paths[1].setAttribute('d',`M${knee.x} ${knee.y} C${knee.x+bend} ${knee.y} ${hock.x-bend} ${hock.y-7} ${hock.x} ${hock.y}`);
        leg.paths[2].setAttribute('d',`M${hock.x} ${hock.y} Q${hock.x+bend} ${hock.y+7} ${tip.x} ${tip.y}`);
        continue;
      }
      leg.paths[0].setAttribute('d',`M${root.x} ${root.y} Q${root.x+side*9} ${root.y-2} ${knee.x} ${knee.y}`);
      leg.paths[1].setAttribute('d',`M${knee.x} ${knee.y} Q${knee.x+side*4} ${knee.y+(hock.y-knee.y)*.27} ${hock.x} ${hock.y}`);
      leg.paths[2].setAttribute('d',`M${hock.x} ${hock.y} Q${tip.x-side*9} ${tip.y-(tip.y-hock.y)*.36} ${tip.x} ${tip.y}`);
    }
    lastWidth=pixels;
  }
  return {draw,width,height};
}
