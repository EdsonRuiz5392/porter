# Guía para ejecutar las pruebas y generar la evidencia

Esta guía dice **cómo** correr las pruebas. Qué comprueba cada una está en [`README.md`](README.md).

La evidencia de la entrega final se genera en dos partes que se pueden correr en días distintos:

1. **Antes:** el código del Avance 02 con las pruebas actuales. Ya está en el repositorio (PR #63, carpeta `verif/results/antes_avance02/`).
2. **Después:** el código actual, ya subido al repositorio. Ya está en el repositorio (PR #84, issue #73).

Cada parte es un solo comando. Repetirlas sirve para que otra persona, por ejemplo el equipo que hace la verificación cruzada, compruebe los resultados.

## 1. Requisitos

- Linux, o WSL en Windows (Ubuntu o Kali).
- Python 3.10 o superior: `python3 --version`. Si no está: `sudo apt install python3`.
- Un **usuario normal**, no root. Si la terminal muestra `#` en vez de `$`, sal con `exit`.
- No hay que instalar nada más.

### En WSL: trabajar en el disco de Linux, no en el de Windows

- `/mnt/c/...` es el disco de Windows visto desde WSL. Ahí SQLite y la creación de procesos son lentos y poco confiables, y las pruebas pueden fallar por el entorno y no por el código.
- `~` (por ejemplo `/home/<usuario>`) es el disco de Linux de WSL. Todo se hace ahí.
- Para comprobarlo, dentro de la carpeta de trabajo:
  ```bash
  df -T .
  ```
  - Debe decir **`ext4`**.
  - Si dice `9p` o `drvfs`, estás en el disco de Windows: cámbiate a `~`.
- `run_evidencia.py` se niega a correr si detecta que la carpeta está en `/mnt/...`.
- Los archivos descargados en Windows se copian desde `/mnt/c/Users/<USUARIO_WINDOWS>/Downloads/`.

Durante la ejecución, no uses la computadora para otra cosa pesada y no la dejes suspenderse.

## 2. Parte 1: antes (código del Avance 02)

Necesitas el `src/` del Avance 02. Se puede sacar del propio repositorio, del commit `3960a29`:

```bash
git clone https://github.com/EdsonRuiz5392/porter.git ~/jr-antes
cd ~/jr-antes
mkdir -p antes && git archive 3960a29 src | tar -x -C antes   # crea antes/src/
df -T .                                                        # ext4
```

La carpeta debe quedar así:

```
~/jr-antes/
├── verif/scripts/     las pruebas actuales
└── antes/src/         el código del Avance 02
```

Antes de ejecutar, mueve a otro lado las carpetas del "antes" que ya trae el repositorio, porque la evidencia no se sobrescribe:

```bash
mkdir -p ~/jr-respaldo && mv verif/results/antes_avance02 verif/results/repeticiones_avance03 ~/jr-respaldo/
python3 verif/scripts/run_evidencia.py --solo-antes --antes antes
```

Tarda de 10 a 15 minutos. Muestra una línea por cada corrida terminada.

**Qué queda en `~/jr-antes/verif/results/`:**
- `antes_avance02/`
- `repeticiones_avance03/con_carga/avance02-tc022-01` … `-08`

## 3. Parte 2: después (código actual)

```bash
git clone https://github.com/EdsonRuiz5392/porter.git ~/jr-despues
cd ~/jr-despues
df -T .                                       # ext4
mkdir -p ~/jr-respaldo2 && mv verif/results/despues_avance03* verif/results/RESUMEN_avance03.md ~/jr-respaldo2/
python3 verif/scripts/run_evidencia.py --solo-despues
```

Si `repeticiones_avance03/` ya trae carpetas `corregido-*`, muévelas también a `~/jr-respaldo2/`. Tarda de 20 a 45 minutos, según la máquina.

**Qué queda en `~/jr-despues/verif/results/`:**
- `despues_avance03/`
- `despues_avance03_corrida2/`
- `repeticiones_avance03/sin_carga/`
- `repeticiones_avance03/con_carga/corregido-*`
- `repeticiones_avance03/README.md`
- `RESUMEN_avance03.md`. Si encuentra la carpeta `antes_avance02/`, la incluye.

**Qué hacer con eso:** revisarlo (sección 4). Si es evidencia oficial del equipo, se sube con el flujo del repositorio: un issue, una rama propia, commits que citen el issue y un PR con `Closes #N` que aprueben los demás integrantes. No se hace push directo a `main`.

## 4. Revisar los resultados

1. Abrir `verif/results/RESUMEN_avance03.md`. Tiene:
   - una tabla con cada corrida completa: código probado, fecha y resultado;
   - una tabla de repeticiones: cuántas corridas de cada grupo pasaron, con y sin carga;
   - la lista de pruebas que no pasaron, si hubo.
2. Para ver el detalle de una corrida, abrir su `resumen.md`. Tiene:
   - el resultado por caso TC;
   - cada prueba con su motivo de falla;
   - la versión (`version.txt`) y el entorno (`entorno.txt`). La fecha está en UTC: en Guadalajara son 6 horas menos.
3. Para investigar una falla, descomprimir las bitácoras de esa corrida:
   ```bash
   cd verif/results/<carpeta> && tar xzf servicios.tar.gz && ls servicios/
   ```
4. Anotar en las fichas de `verif/test-cases/` el resultado, quién ejecutó la corrida y en qué entorno.

**Si algo falla:** no borres ni edites la carpeta. Se deja tal cual, se avisa al equipo y se abre un issue con el nombre de la carpeta y la prueba que falló.

## 5. Construcción desde un clon limpio (TC-014)

Se hace en el entorno de referencia (Ubuntu 24.04), siguiendo solo el README, y se guarda la transcripción con `script`:

```bash
mkdir -p /tmp/clon-limpio && cd /tmp/clon-limpio
script -q /tmp/TC-014.txt                     # desde aquí se graba todo
git clone https://github.com/EdsonRuiz5392/porter.git && cd porter
python3 -m venv .venv && source .venv/bin/activate && pip install -r src/requirements.txt
python3 verif/scripts/run_verificacion.py --run-id "$(date +%F)_tc014-clon-limpio-ubuntu"
exit                                          # termina la grabación
```

Los pasos completos, con el servicio y un trabajo de prueba, están en [`verif/test-cases/TC-014.md`](../test-cases/TC-014.md). La transcripción se copia como `TC-014.txt` dentro de la carpeta de resultados de esa corrida.

## 6. Problemas comunes

| Mensaje o situación | Qué hacer |
|---|---|
| `Ya existen estas carpetas o archivos y la evidencia no se sobrescribe` | Esa parte ya se había corrido, o se interrumpió a la mitad. Mueve las carpetas que lista y vuelve a correr |
| `La carpeta ... está en el disco de Windows` | Estás en `/mnt/c/...`. Repite los pasos dentro de `~` |
| `No se encontró src/` | En la parte 2, corre desde la raíz del clon, donde están `src/` y `verif/` |
| `En ... no hay un src/ de JobRunner` | La ruta de `--antes` no tiene el código del Avance 02. Revisa que exista `antes/src/servicio/main.py` |
| `[!] Estás como root` | Sal de root (`exit`) y repite con tu usuario |
| Se cortó a la mitad (Ctrl+C, apagón) | Lo que alcanzó a terminar quedó guardado. Mueve esas carpetas a otro lado y vuelve a correr la parte completa |

### Probar antes de la corrida oficial

Para comprobar que todo está bien puesto sin gastar el tiempo completo, agrega `--prueba-rapida` a cualquiera de los dos comandos. Hace cada cosa una sola vez, en unos 5 minutos, y lo guarda aparte en `verif/results/prueba_rapida/`, sin tocar las carpetas oficiales. Después se puede borrar.

```bash
python3 verif/scripts/run_evidencia.py --solo-antes --antes antes --prueba-rapida
python3 verif/scripts/run_evidencia.py --solo-despues --prueba-rapida
```

## 7. Correr las pruebas una sola vez

Para correr todas las pruebas contra el `src/` de al lado, sin repeticiones:

```bash
python3 verif/scripts/run_verificacion.py                       # todas
python3 verif/scripts/run_verificacion.py --filtro tc022        # solo los archivos test_*tc022*
python3 verif/scripts/run_verificacion.py --run-id mi-corrida   # nombre propio para la carpeta
```

Imprime `Resultado global: PASS` o `FAIL` y guarda la evidencia en `verif/results/<run-id>/`.

---

Guía original del equipo para el avance 3 (entregada junto con `scripts.zip`); Edson la incorporó al repositorio con las rutas reales y el flujo de PR.
