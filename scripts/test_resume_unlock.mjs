// Synthetic values only. No real private resume data or password in CI.
import {randomBytes, pbkdf2Sync, createCipheriv} from 'node:crypto';
import {strict as assert} from 'node:assert';
import {decryptResume} from '../Orz/static/js/resume-unlock.js';
const profile = 'wangzhizhou';
export const password = 'ci-only-fixture-not-a-real-secret-123';
export const pdf = Buffer.from('%PDF-1.4\n%%EOF\n');
const payload = {version:1, profile, birthDate:'示例日期', hometown:'示例籍贯', phone:'00000000000', pdf:pdf.toString('base64')};
export function fixture() {
  const salt = randomBytes(16), nonce = randomBytes(12);
  const cipher = createCipheriv('aes-256-gcm',pbkdf2Sync(password,salt,600000,32,'sha256'),nonce);
  cipher.setAAD(Buffer.from('jokerhub-resume-v1:'+profile));
  const ciphertext = Buffer.concat([cipher.update(JSON.stringify(payload)),cipher.final(),cipher.getAuthTag()]);
  return Buffer.concat([Buffer.from('JHR1'),salt,nonce,ciphertext]);
}
if (process.argv.includes('--fixture')) {
  process.stdout.write(fixture().toString('base64'));
} else {
  const blob = fixture();
  const unlocked = await decryptResume(blob,password,profile);
  assert.equal(unlocked.birthDate,payload.birthDate);
  assert.equal(unlocked.hometown,payload.hometown);
  assert.equal(unlocked.phone,payload.phone);
  assert.deepEqual(Buffer.from(unlocked.pdf),pdf);
  await assert.rejects(decryptResume(blob,'wrong',profile));
  await assert.rejects(decryptResume(blob,password,'other-profile'));
  const tampered = Buffer.from(blob); tampered[tampered.length-1] ^= 1;
  await assert.rejects(decryptResume(tampered,password,profile));
  await assert.rejects(decryptResume(Buffer.from('plaintext'),password,profile));
  console.log('Authenticated resume encryption: valid, wrong password, tamper, wrong profile, invalid envelope passed');
}
