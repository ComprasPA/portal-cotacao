/**
 * Portal de Cotação — recebe os anexos do portal e salva numa pasta do Drive do dono do script.
 * Implantado como "App da Web": executar como EU, acesso "Qualquer pessoa".
 * Só aceita envios com o TOKEN gerado por configurar() (o mesmo vai em anexos_token nos Secrets do Streamlit).
 */
const PASTA = 'Portal de Cotação — Anexos';

/** Rodar uma vez no editor: cria o token e a pasta e mostra os dois no log de execução. */
function configurar() {
  const p = PropertiesService.getScriptProperties();
  if (!p.getProperty('TOKEN')) {
    p.setProperty('TOKEN', Utilities.getUuid().replace(/-/g, '') + Utilities.getUuid().replace(/-/g, ''));
  }
  Logger.log('TOKEN=' + p.getProperty('TOKEN'));
  Logger.log('PASTA=' + pasta_().getUrl());
}

function pasta_() {
  const p = PropertiesService.getScriptProperties();
  const id = p.getProperty('PASTA_ID');
  if (id) {
    try { return DriveApp.getFolderById(id); } catch (e) { /* pasta apagada: cria de novo */ }
  }
  const achadas = DriveApp.getFoldersByName(PASTA);
  const pasta = achadas.hasNext() ? achadas.next() : DriveApp.createFolder(PASTA);
  p.setProperty('PASTA_ID', pasta.getId());
  return pasta;
}

function doPost(e) {
  const resposta = o => ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
  try {
    const d = JSON.parse(e.postData.contents);
    const token = PropertiesService.getScriptProperties().getProperty('TOKEN');
    if (!token || d.token !== token) return resposta({ erro: 'token invalido' });
    const blob = Utilities.newBlob(Utilities.base64Decode(d.conteudo), d.tipo || 'application/octet-stream', d.nome);
    const arq = pasta_().createFile(blob);
    return resposta({ url: arq.getUrl(), id: arq.getId() });
  } catch (err) {
    return resposta({ erro: String(err) });
  }
}
