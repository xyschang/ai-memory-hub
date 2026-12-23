"use strict";

let reviewGeneration=0;
const reviewLabel={approve:'批准',reject:'拒絕',return:'退回修訂'};
function clearHumanReviews(){
  ++reviewGeneration;
  $('humanReviews').replaceChildren();
  $('reviewNotice').textContent='完成配對並連線後可查看人工審核清單。';
}

function reviewText(parent,tag,text){
  const node=document.createElement(tag);
  node.textContent=text;
  parent.append(node);
  return node;
}

async function loadHumanReviews(taskId=null){
  const generation=++reviewGeneration;
  const list=$('humanReviews'), notice=$('reviewNotice');
  list.replaceChildren();
  try{
    const {rows}=await remoteCall('reviews',undefined,'');
    if(generation!==reviewGeneration)return;
    notice.textContent=rows.length?'共有 '+rows.length+' 筆審核項目。':'目前沒有人工審核項目。';
    for(const item of rows){
      const card=document.createElement('article');
      card.className='card';
      card.dataset.taskId=item.task_id;
      reviewText(card,'h3',item.title);
      reviewText(card,'p','v'+item.version+' · '+item.state);
      if(mobileReviewToken){
        const open=reviewText(card,'button','查看草稿與引文');
        open.className='reviewControl';
        open.type='button';
        open.onclick=()=>showHumanReview(card,item.task_id,generation);
      }
      list.append(card);
      if(taskId===item.task_id && mobileReviewToken)await showHumanReview(card,taskId,generation);
    }
  }catch(error){
    if(generation===reviewGeneration)notice.textContent=error.message;
  }
}

async function showHumanReview(card,id,generation){
  const notice=$('reviewNotice');
  try{
    const item=await remoteCall('reviews/'+encodeURIComponent(id),undefined,mobileReviewToken);
    if(generation!==reviewGeneration)return;
    card.replaceChildren();
    reviewText(card,'h3',item.title+' · v'+item.version);
    reviewText(card,'p',item.state);
    if(item.state==='人工已批准'){
      const download=reviewText(card,'button','下載已批准文件 v'+item.version);
      download.className='reviewControl';
      download.onclick=async()=>{
        try{
          const file=await remoteCall('reviews/'+encodeURIComponent(id)+'/approved/'+item.version,undefined,mobileReviewToken);
          if(generation!==reviewGeneration)return;
          const url=URL.createObjectURL(new Blob([file.content],{type:'text/markdown;charset=utf-8'}));
          const link=document.createElement('a');
          link.href=url;link.download=file.name;document.body.append(link);link.click();link.remove();
          setTimeout(()=>URL.revokeObjectURL(url),60000);
        }catch(error){notice.textContent=error.message;}
      };
    }
    if(item.changes){
      const changes=document.createElement('details');
      changes.className='revisionChanges';
      reviewText(changes,'summary','查看本次修改');
      const returned=[...item.history].reverse().find(event=>event.state_after==='退回修訂');
      if(returned)reviewText(changes,'p','上次退回原因　'+returned.reason);
      for(const line of item.changes.split('\n').slice(2)){
        if(!['+','-'].includes(line[0])||!line.slice(1).trim())continue;
        const row=reviewText(changes,'p',line.slice(1));
        const added=line[0]==='+';
        row.className=added?'addedLine':'removedLine';
        const label=document.createElement('strong');
        label.textContent=added?'新增　':'移除　';
        row.prepend(label);
      }
      card.append(changes);
    }
    const text=reviewText(card,'p',item.draft);
    text.style.whiteSpace='pre-wrap';
    reviewText(card,'h4','來源引文');
    for(const source of item.sources){
      reviewText(card,'p','['+source.id+'] '+source.file+' 第 '+source.line+' 行 · '+source.text);
    }
    reviewText(card,'h4','審核歷史');
    for(const event of item.history){
      reviewText(card,'p',event.stamp+' UTC · '+event.actor+' · '+event.state_before+' → '+event.state_after+' · '+event.reason);
      if(event.draft_before!==event.draft_after){
        const changes=document.createElement('details');
        reviewText(changes,'summary','查看修訂前後');
        reviewText(changes,'p',event.draft_before).style.whiteSpace='pre-wrap';
        reviewText(changes,'p',event.draft_after).style.whiteSpace='pre-wrap';
        card.append(changes);
      }
    }
    if(item.state!=='待人工審核')return;
    const label=reviewText(card,'label','審核理由');
    const reason=document.createElement('textarea');
    reason.maxLength=2000;
    reason.rows=3;
    label.append(reason);
    const decisions=document.createElement('div');
    decisions.className='reviewDecisions';
    card.append(decisions);
    for(const [action,caption] of Object.entries(reviewLabel)){
      const button=reviewText(decisions,'button',caption);
      button.className=action==='approve'?'reviewControl reviewApprove':'reviewControl';
      button.type='button';
      button.onclick=async()=>{
        if(!reason.value.trim()){notice.textContent='請填寫審核理由。';return;}
        button.disabled=true;
        try{
          await remoteCall('review-decision',{id,action,reason:reason.value,version:item.version},mobileReviewToken);
          if(generation===reviewGeneration)await loadHumanReviews();
        }catch(error){notice.textContent=error.message;button.disabled=false;}
      };
    }
  }catch(error){
    if(generation===reviewGeneration)notice.textContent=error.message;
  }
}

$('reviewRefresh').onclick=()=>loadHumanReviews();
