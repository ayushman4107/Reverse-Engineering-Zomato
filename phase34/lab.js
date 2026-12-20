const api=fetch.bind(window);
function renderTrip(){
 const o=state.order,panel=$('trip');panel.hidden=!o;panel.replaceChildren();if(!o)return;
 const stage={awaiting_payment:'Checking payment',placed:'Waiting for kitchen',cooking:'Preparing lunch',ready:'Meal ready',en_route:'On the way',delivered:'Delivered',cancelled:'Cancelled'};
 const labels={payment:'Check payment',accept:'Kitchen accepts',assign:'Assign rider',arrive:'Rider arrives',ready:'Meal ready',pickup:'Collect meal',deliver:'Deliver meal',refund:'Check refund'};
 const controls=el('div',undefined,'line');
 const send=kind=>update({kind,order:o.id,revision:o.rev});
 if(o.next)controls.append(button(labels[o.next],()=>send('advance'),'primary','advance'));
 if(['placed','cooking','ready'].includes(o.stage))controls.append(button('Cancel order',()=>send('cancel'),'','cancel'));
 panel.append(el('small','Latest demo order · '+o.name),el('h2',stage[o.stage]||o.stage),
  el('p',paymentSummary(o)),controls);
}
