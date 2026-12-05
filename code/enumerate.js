// Exhaustively branch only when a labelled crew can accept its next job.
// States before the next assignment are shared by every descendant schedule.
'use strict';
const fs = require('fs'), path = require('path');
const args = process.argv.slice(2);
const usage = [
    'Usage: node code/enumerate.js INPUT.json OUTPUT.json WORK ROAD SIGNAL [VARIANT] [TRACE.json]',
    '  WORK    Reference repair duration in minutes (30 or 120 in the study).',
    '  ROAD    Set to 1 to include physical road damage or 0 for intact roads.',
    '  SIGNAL  Set to 1 to include signal delay or 0 to omit it.',
    '  VARIANT base (default), closure (45-minute depot closure), or legacy (rapid clearance).',
    '  TRACE   Optional JSON list of {guide, plan} records. Each plan is a list of crew queues.',
].join('\n');
if (args.includes('--help') || args.includes('-h')) {
    console.log(usage);
    process.exit(0);
}
const [input, output, workArg, roadArg, signalArg, variant='base', traceArg] = args;
const work=Number(workArg), damaged=Number(roadArg), signal=Number(signalArg);
if (args.length < 5 || args.length > 7 || !Number.isFinite(work) || work <= 0 ||
    !['0', '1'].includes(roadArg) || !['0', '1'].includes(signalArg) ||
    !['base', 'closure', 'legacy'].includes(variant)) {
    console.error(usage);
    process.exit(1);
}
const net = JSON.parse(fs.readFileSync(input)), n=net.jobs, all=(1<<n)-1;
const edges=net.pair_nodes, nodes=net.node_xy.length, speed=[1,.8,.5,.2,.05];
const totalDemand=net.demand.reduce((a,b)=>a+b,0);
const baseCostSum=net.flow.reduce((a,f,i)=>a+f*net.base[i],0);
const physical=net.link_damage.map(x=>damaged ? x:0), release=edges.map(()=>0);
const order=edges.map((_,i)=>i).filter(i=>physical[i]).sort((i,j)=>net.flow[j]-net.flow[i] || i-j);
let clearance=0;
for(const i of order) {
    clearance+=net.roadwork[i]/1.5*(variant==='legacy'?1:60);
    release[i]=clearance;
}
if(variant==='closure') edges.forEach((e,i)=>{
    if(e.includes(net.depots[0])) { physical[i]=3; release[i]=45; }
});
const epochs=[...new Set([0,...release])].sort((a,b)=>a-b);
const stateTable=new Map();
function environment(mask,stage,guide) {
    const key=(mask*epochs.length+stage)*3+guide;
    if(stateTable.has(key)) return stateTable.get(key);
    const zone=net.demand.map(()=>1);
    for(const [z,j] of net.chain) zone[z]=Math.min(zone[z],mask&(1<<j)?1:net.initial_capacity[j]);
    const power=zone.reduce((s,z,i)=>s+(1-z)*net.demand[i],0)/totalDemand;
    const outage=edges.map(()=>0);
    net.membership_link.forEach((e,i)=>{outage[e]+=net.membership_weight[i]*(1-zone[net.membership_zone[i]]);});
    let total=0;
    const cost=[],blocked=[];
    for(let i=0;i<edges.length;i++) {
        const level=release[i]>epochs[stage]?physical[i]:0, sp=speed[level];
        const free=net.freeflow[i]/sp, cap=net.capacity[i]*Math.max(.1,sp);
        const road=free*(1+.15*(net.flow[i]/cap)**4);
        const traffic=free*(1+.15*(net.flow[i]/(cap*Math.max(.1,1-.5*signal*outage[i])))**4);
        total+=net.flow[i]*traffic;
        cost.push(guide===0?net.base[i]:guide===1?road:traffic);
        blocked.push(level>=3);
    }
    // Floyd-Warshall on the simple synthetic graph only; node pairs have unique finite
    // costs almost surely. Cached paths stay fixed mid-trip while occupied-edge speed changes.
    const dist=Array.from({length:nodes},(_,u)=>Array.from({length:nodes},(_,v)=>u===v?0:Infinity));
    const next=Array.from({length:nodes},()=>Array(nodes).fill(-1));
    for(let i=0;i<edges.length;i++) if(!blocked[i]) {
        const [u,v]=edges[i];dist[u][v]=dist[v][u]=cost[i];next[u][v]=next[v][u]=i;
    }
    for(let k=0;k<nodes;k++) for(let u=0;u<nodes;u++) for(let v=0;v<nodes;v++) {
        const d=dist[u][k]+dist[k][v];
        if(d<dist[u][v]-1e-12) {dist[u][v]=d;next[u][v]=next[u][k];}
    }
    const routes=Array.from({length:nodes},(_,u)=>net.site_nodes.slice(0,n).map(v=>{
        if(!Number.isFinite(dist[u][v])) return null;
        const route=[];let at=u;
        while(at!==v) {const i=next[at][v];route.push(i);at=edges[i][0]===at?edges[i][1]:edges[i][0];}
        return route;
    }));
    const result={power,passenger:1-Math.min(1,baseCostSum/total),cost,routes,dist};
    stateTable.set(key,result);return result;
}
const IDLE=0,MOVE=1,WORK=2,RETIRED=3,WAIT=4;
const scale=9**8;
function encode(queue) {return queue.reduce((s,j)=>s*9+j+1,0);}
function decode(code) {const q=[];while(code){q.unshift((code%9)-1);code=Math.floor(code/9);}return q;}
function rng(seed) {let v=seed>>>0;return ()=>{v=(Math.imul(1664525,v)+1013904223)>>>0;return v/4294967296;};}
function sampleMap(k,first) {
    const rest=Array.from({length:n},(_,j)=>j).filter(j=>!first.includes(j));
    const result=new Map();
    for(const [offset,seed] of [[0,73101],[2,198811]]) {
        const rand=rng(seed), seen=new Set();
        const factorial=rest.reduce((x,_,i)=>x*(i+1),1);
        const split=k===2 && !first.includes(-1);
        const limit=Math.min(64,factorial*(split?rest.length+1:1));
        while(seen.size<limit) {
            const perm=[...rest];
            for(let j=perm.length-1;j>0;j--) {const i=Math.floor(rand()*(j+1));[perm[j],perm[i]]=[perm[i],perm[j]];}
            const cut=split?Math.floor(rand()*(perm.length+1)):first[0]===-1?0:perm.length;
            const a=first[0]===-1?[]:[first[0],...perm.slice(0,cut)];
            const b=k===2 && first[1]!==-1?[first[1],...perm.slice(cut)]:[];
            const key=encode(a)*scale+encode(b);
            if(seen.has(key)) continue;
            seen.add(key);
            const bits=offset===2?4:(seen.size<=32?3:2);
            result.set(key,(result.get(key)||0)|bits);
        }
    }
    return result;
}
const results=[],debug=[];
function solve(k,guide,fixed=null) {
    const groups=new Map();let count=0;
    const initial=environment(0,0,guide);
    function group(first) {
        const label=first.join('|');
        if(!groups.has(label))groups.set(label,{first:label,samples:sampleMap(k,first),count:0,censored:0,best:{}});
        return groups.get(label);
    }
    function terminal(s) {
        count++;
        const a=s.crews[0],b=s.crews[1],g=group(s.crews.map(c=>c.first));
        const key=a.code*scale+(b?b.code:0),bits=g.samples.get(key)||0;
        g.count++;if(s.t>1440)g.censored++;
        for(const [set,flag] of [['exact',true],['B',bits&1],['2B',bits&2],['restart',bits&4]]) if(flag) {
            for(const objective of ['power','equal']) {
                const score=objective==='power'?s.power:(s.power+s.passenger)/2;
                const tag=set+'_'+objective, old=g.best[tag];
                if(!old || score<old.score-1e-11 || (Math.abs(score-old.score)<=1e-11 && key<old.key)) {
                    g.best[tag]={score,power:s.power,passenger:s.passenger,key,travel:s.travel,censored:s.t>1440,
                        plan:s.crews.map(c=>decode(c.code).join('-')).join('|')};
                }
            }
        }
        if(n===4 || fixed)debug.push({crews:k,guide,plan:s.crews.map(c=>decode(c.code).join('-')).join('|'),
            power:s.power,passenger:s.passenger,first_depart0:a.firstDepart,events:fixed?s.log:undefined});
    }
    function record(s,type,c) {
        if(fixed) s.log.push({t:s.t,type,crew:s.crews.indexOf(c),job:c.job,served:s.mask});
    }
    function start(s,c,env) {
        const route=env.routes[c.node][c.job];
        if(route===null) {c.mode=WAIT;return;}
        if(c.firstDepart===null)c.firstDepart=s.t;
        record(s,'depart',c);
        c.route=route;c.index=0;c.left=1;
        if(route.length)c.mode=MOVE;
        else {c.mode=WORK;c.done=s.t+work*net.sitework[c.job];record(s,'arrive',c);}
    }
    function branch(s,i,j,env) {
        const child={...s,crews:s.crews.map(c=>({...c})),log:fixed?s.log.slice():null};
        const c=child.crews[i];
        if(j<0)c.mode=RETIRED;
        else {
            c.job=j;if(!c.code)c.first=j;
            c.code=c.code*9+j+1;c.length++;child.remaining^=1<<j;
            start(child,c,env);
        }
        advance(child);
    }
    function advance(s) {
        for(;;) {
            const env=environment(s.mask,s.stage,guide);
            for(const c of s.crews) if(c.mode===WAIT)start(s,c,env);
            if(s.remaining) {
                const i=s.crews.findIndex(c=>c.mode===IDLE);
                if(i>=0) {
                    if(fixed) {
                        const next=fixed[i][s.crews[i].length]??-1;
                        return branch(s,i,next,env);
                    }
                    for(let j=0;j<n;j++)if(s.remaining&(1<<j))branch(s,i,j,env);
                    if(k===2 && s.crews[1-i].mode!==RETIRED)branch(s,i,-1,env);
                    return;
                }
            }
            if(s.mask===all && s.stage===epochs.length-1) {terminal(s);return;}
            let next=epochs[s.stage+1]??Infinity;
            for(const c of s.crews) {
                if(c.mode===MOVE) {
                    c.edgeCost=env.cost[c.route[c.index]];
                    c.edgeEnd=s.t+c.left*c.edgeCost;
                    next=Math.min(next,c.edgeEnd);
                }else if(c.mode===WORK)next=Math.min(next,c.done);
            }
            if(!(next>=s.t) || !Number.isFinite(next))throw Error('Nonfinite or nonmonotone event');
            const dt=next-s.t;
            const observed=Math.max(0,Math.min(next,1440)-Math.min(s.t,1440));
            s.power+=observed*env.power;s.passenger+=observed*env.passenger;s.t=next;
            for(const c of s.crews) {
                if(c.mode===MOVE) {
                    s.travel+=observed;
                    if(next>=c.edgeEnd) {
                        c.index++;c.left=1;
                        if(c.index===c.route.length) {
                            c.mode=WORK;c.node=net.site_nodes[c.job];c.done=next+work*net.sitework[c.job];record(s,'arrive',c);
                        }
                    }else c.left=Math.max(0,c.left-dt/c.edgeCost);
                }else if(c.mode===WORK && next>=c.done) {
                    c.mode=IDLE;s.mask|=1<<c.job;record(s,'complete',c);
                }
            }
            if(next===epochs[s.stage+1])s.stage++;
        }
    }
    advance({remaining:all,mask:0,t:0,stage:0,power:0,passenger:0,travel:0,log:fixed?[]:null,
        crews:net.depots.slice(0,k).map(node=>({node,job:-1,mode:IDLE,first:-1,code:0,length:0,firstDepart:null}))});
    if(!fixed) {
        const factorial=Array.from({length:n},(_,i)=>i+1).reduce((a,b)=>a*b,1);
        if(count!==factorial*(k===2?n+1:1))throw Error('Incomplete schedule enumeration: '+count);
        for(const g of groups.values()) {
            if(Object.keys(g.best).length!==8)throw Error('Missing conditional search result');
            results.push({crews:k,guide,first:g.first,count:g.count,censored:g.censored,best:g.best});
        }
    }
    return {initialDeficit:initial.power};
}
if(traceArg) {
    const req=JSON.parse(fs.readFileSync(traceArg));
    if (!Array.isArray(req)) throw Error('Expected a list of trace requests.');
    for (const {guide, plan} of req) {
        if (![0, 1, 2].includes(guide) || !Array.isArray(plan) ||
            ![1, 2].includes(plan.length) || !plan.every(Array.isArray)) {
            throw Error('Each trace requires a guide (0, 1, or 2) and one or two crew queues.');
        }
        const jobs = plan.flat();
        if (jobs.length !== n || new Set(jobs).size !== n ||
            jobs.some(job => !Number.isInteger(job) || job < 0 || job >= n)) {
            throw Error('Each job must appear exactly once across the crew queues.');
        }
        solve(plan.length,guide,plan);
    }
}else{
    for(const k of [1,2])for(const g of [0,1,2])solve(k,g);
}
const full=environment(0,0,2), phys=environment(0,0,1);
const finiteInitial=net.depots.flatMap(d=>net.site_nodes.slice(0,n).map(v=>[full.dist[d][v],phys.dist[d][v]]))
    .filter(([x,y])=>Number.isFinite(x)&&Number.isFinite(y));
const value={family:net.family,seed:net.seed,jobs:n,work,damaged,signal,variant,results,
    clocks:epochs,initialDeficit:full.power,siteWork:net.sitework.slice(0,n).reduce((a,b)=>a+b,0)*work,
    initialSignalSpread:finiteInitial.length?Math.max(...finiteInitial.map(([a,b])=>a-b))-Math.min(...finiteInitial.map(([a,b])=>a-b)):null,
    debug:n===4||traceArg?debug:undefined};
fs.mkdirSync(path.dirname(output),{recursive:true});
const temporaryOutput = output + '.' + process.pid + '.tmp';
fs.writeFileSync(temporaryOutput,JSON.stringify(value));
fs.renameSync(temporaryOutput,output);
