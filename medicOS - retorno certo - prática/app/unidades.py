"""As unidades, a equipe e os cartões, lidos de unidades.yaml cada vez que o sistema liga.

Nada é apagado: quem sai da lista some da entrada, mas o que já fez continua no histórico.
"""
import yaml

from . import banco, cartoes, config

TIPOS = {"upa", "ubs"}
PAPEIS = {"enfermagem", "medicina", "acs"}


def ler() -> dict:
    dados = yaml.safe_load(config.UNIDADES.read_text(encoding="utf-8")) or {}
    unidades, profissionais = dados.get("unidades") or [], dados.get("profissionais") or []
    erros = []
    ids_unidades = {u.get("id") for u in unidades}
    for u in unidades:
        if u.get("tipo") not in TIPOS or not u.get("id") or not u.get("nome"):
            erros.append(f"unidade {u}: precisa de id, nome e tipo upa ou ubs")
    for x in profissionais:
        if x.get("papel") not in PAPEIS or x.get("unidade") not in ids_unidades or not x.get("id") or not x.get("nome"):
            erros.append(f"profissional {x}: precisa de id, nome, papel ({', '.join(sorted(PAPEIS))}) e uma unidade da lista")
    tipo = {u["id"]: u["tipo"] for u in unidades if u.get("id")}
    for u in unidades:
        if u.get("tipo") == "ubs" and not any(x.get("unidade") == u["id"] and x.get("papel") != "acs" for x in profissionais):
            erros.append(f"unidade {u['id']}: toda UBS precisa de alguém da enfermagem")
    if "upa" not in tipo.values() or "ubs" not in tipo.values():
        erros.append("o sistema precisa de pelo menos uma UPA e uma UBS")
    if erros:
        raise SystemExit("Erro em unidades.yaml:\n  " + "\n  ".join(erros))
    return {"unidades": unidades, "profissionais": profissionais, "cartoes": int(dados.get("cartoes") or 30)}


def carregar() -> None:
    dados = ler()
    for u in dados["unidades"]:
        campos = dict(tipo=u["tipo"], nome=u["nome"], endereco=u.get("endereco", ""), telefone=u.get("telefone", ""))
        if banco.por_id("unidades", u["id"]):
            banco.executar("UPDATE unidades SET tipo = ?, nome = ?, endereco = ?, telefone = ? WHERE id = ?", *campos.values(), u["id"])
        else:
            banco.inserir("unidades", id=u["id"], **campos)
    ordem: dict[str, int] = {}
    ativos = []
    for x in dados["profissionais"]:
        ordem[x["unidade"]] = ordem.get(x["unidade"], 0) + 1
        campos = dict(nome=x["nome"], papel=x["papel"], unidade_id=x["unidade"], ordem=ordem[x["unidade"]])
        if banco.por_id("profissionais", x["id"]):
            banco.executar("UPDATE profissionais SET nome = ?, papel = ?, unidade_id = ?, ordem = ? WHERE id = ?", *campos.values(), x["id"])
        else:
            banco.inserir("profissionais", id=x["id"], **campos)
        ativos.append(x["id"])
    # Quem saiu da lista vai para o fim da fila e não recebe alerta novo.
    vagas = ", ".join("?" * len(ativos))
    banco.executar(f"UPDATE profissionais SET ordem = 1000 WHERE id NOT IN ({vagas})", *ativos)
    cartoes.criar(dados["cartoes"])


def ativos() -> list[dict]:
    return banco.todos("SELECT * FROM profissionais WHERE ordem < 1000 ORDER BY unidade_id, ordem")
