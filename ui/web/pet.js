// Robozinho que anda na parte de baixo da tela. Quem escolhe a pose e
// move a janela é o Python (desktop_app._pet_loop); aqui só a aparência.
const bot = document.getElementById('bot');
const POSES = ['walk', 'sit', 'sleep', 'play', 'listen', 'air', 'happy', 'search', 'think', 'read', 'dance', 'look', 'yawn'];

function setPose(pose, direction) {
  POSES.forEach(name => bot.classList.toggle(name, name === pose));
  bot.classList.toggle('left', direction < 0);
  document.body.classList.toggle('left', direction < 0);
  document.body.classList.toggle('sleep', pose === 'sleep');
}

async function refresh() {
  try {
    const data = await (await fetch('/status')).json();
    const alert = data.status.startsWith('Erro') || data.status.startsWith('Alerta');
    document.documentElement.style.setProperty('--c', alert ? '#ff3b5c' : '#22e5ff');
    bot.classList.toggle('talking', data.status === 'Falando');
  } catch (error) {
    // servidor reiniciando - tenta de novo no próximo ciclo
  }
}

// Clique simples abre o HUD; clique duplo faz ele pular de alegria;
// arrastar (o pywebview move a janela) não conta como clique.
let downAt = null;
let clickTimer = null;
document.addEventListener('mousedown', event => { downAt = [event.screenX, event.screenY]; });
bot.addEventListener('click', event => {
  if (!window.pywebview || !downAt) return;
  const moved = Math.abs(event.screenX - downAt[0]) + Math.abs(event.screenY - downAt[1]);
  if (moved > 4) return;
  if (clickTimer) {
    clearTimeout(clickTimer);
    clickTimer = null;
    window.pywebview.api.poke();
    return;
  }
  clickTimer = setTimeout(() => {
    clickTimer = null;
    window.pywebview.api.show_hud();
  }, 280);
});

setInterval(refresh, 700);
refresh();
