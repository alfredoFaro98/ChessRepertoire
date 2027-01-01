// ChessTrainer si apre da localhost, come le altre app di Apollo. Chi arriva dal vecchio indirizzo 127.0.0.1
// viene spostato portando con sé le preferenze del browser (aspetto, ordine delle card, record).
// Alla prima apertura di localhost si passa una volta sola dal vecchio indirizzo per recuperarle.
(function () {
    'use strict';
    var oldOrigin = 'http://127.0.0.1:5076', newOrigin = 'http://localhost:5076', marker = '#preferenze=', moved = 'chessLocalhost';
    try {
        if (location.origin === oldOrigin) {
            var saved = {};
            for (var i = 0; i < localStorage.length; i++) saved[localStorage.key(i)] = localStorage.getItem(localStorage.key(i));
            var packed = encodeURIComponent(JSON.stringify({ storage: saved }));
            var target = newOrigin + location.pathname + location.search;
            // Django non comunica la provenienza agli altri siti: qui serve, la pagina nuova la controlla.
            var referrer = document.createElement('meta'); referrer.name = 'referrer'; referrer.content = 'origin'; document.head.appendChild(referrer);
            // Un indirizzo troppo lungo non verrebbe aperto: in quel caso si passa senza preferenze.
            location.replace(packed.length < 1000000 ? target + marker + packed : target);
        } else if (location.origin === newOrigin && location.hash.indexOf(marker) === 0) {
            var data = location.hash.slice(marker.length);
            localStorage.setItem(moved, '1');
            history.replaceState(history.state, '', location.pathname + location.search);
            // Si accettano solo dal vecchio indirizzo, e senza sostituire scelte già fatte qui.
            if (document.referrer.indexOf(oldOrigin + '/') !== 0) return;
            var received = JSON.parse(decodeURIComponent(data));
            Object.keys(received.storage || {}).forEach(function (key) {
                if (localStorage.getItem(key) === null) localStorage.setItem(key, String(received.storage[key]));
            });
        } else if (location.origin === newOrigin && localStorage.getItem(moved) === null) {
            localStorage.setItem(moved, '1');
            if (localStorage.getItem(moved) === '1') location.replace(oldOrigin + location.pathname + location.search);
        }
    } catch (error) { /* Preferenze non leggibili: ChessTrainer parte con quelle predefinite. */ }
})();
