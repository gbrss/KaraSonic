// Un Google de mentira para probar la entrada en tu equipo: entra con el correo de ?quien= o el último usado.
import http from 'node:http';
import { createHash } from 'node:crypto';
let quien = process.argv[2] || 'jefe@ejemplo.cl';
const codigos = new Map();
http.createServer(async (q, r) => {
  const u = new URL(q.url, 'http://x');
  if (u.pathname === '/quien') { quien = u.searchParams.get('es'); return r.end('ok'); }
  if (u.pathname === '/autoriza') {
    const c = 'c' + Math.random().toString(36).slice(2); codigos.set(c, { nonce: u.searchParams.get('nonce'), reto: u.searchParams.get('code_challenge'), quien });
    r.writeHead(302, { Location: `${u.searchParams.get('redirect_uri')}?code=${c}&state=${u.searchParams.get('state')}` }); return r.end();
  }
  let t = ''; for await (const x of q) t += x;
  const p = new URLSearchParams(t), d = codigos.get(p.get('code')); codigos.delete(p.get('code'));
  if (!d || createHash('sha256').update(p.get('code_verifier')).digest('base64url') !== d.reto) { r.writeHead(400); return r.end('{}'); }
  const b = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  r.end(JSON.stringify({ id_token: `${b({ alg: 'none' })}.${b({ iss: 'https://accounts.google.com', aud: p.get('client_id'), exp: Date.now() / 1000 + 600, nonce: d.nonce, sub: createHash('md5').update(d.quien).digest('hex'), email: d.quien, email_verified: true })}.x` }));
}).listen(9911, '127.0.0.1');
