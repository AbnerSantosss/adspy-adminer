from adspy.config import setup_logging
from adspy.db import session_scope
from adspy.seeds import run_seeds

if __name__ == "__main__":
    setup_logging()
    with session_scope() as session:
        resultado = run_seeds(session)
    print("Cargas iniciais concluídas:", resultado)
