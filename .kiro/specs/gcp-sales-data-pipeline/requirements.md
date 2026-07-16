# Documento de Requisitos

## Introducción

Esta especificación define los requisitos para una aplicación en la nube de Google Cloud Platform (GCP) que extrae datos de indicadores económicos de la World Bank API de forma semanal, los transforma y los carga en una base de datos de BigQuery. La infraestructura se gestiona con Terraform y el despliegue se realiza mediante Cloud Build como pipeline de CI/CD. Todos los recursos desplegados llevan la etiqueta (label) `client-test` para facilitar la localización, seguimiento y monitoreo de costos.

## Glosario

- **Pipeline**: El flujo de datos completo que extrae, transforma y carga información desde la World Bank API hacia BigQuery.
- **Cloud_Function**: Función serverless de GCP que ejecuta la lógica de extracción y carga de datos.
- **Cloud_Scheduler**: Servicio de GCP que dispara la ejecución programada del Pipeline de forma semanal.
- **BigQuery**: Base de datos analítica de GCP donde se almacenan los datos de ventas.
- **World_Bank_API**: API pública del Banco Mundial (https://api.worldbank.org/v2/) que provee indicadores económicos y de desarrollo. Se utiliza como fuente de datos para la extracción semanal.
- **Label_client-test**: Etiqueta (label) de GCP con clave `client` y valor `test` que se aplica a todos los recursos desplegados para facilitar su localización, seguimiento y monitoreo de costos.
- **Cloud_Build**: Servicio de CI/CD de GCP que construye, prueba y despliega la aplicación.
- **Terraform**: Herramienta de Infraestructura como Código (IaC) que provisiona y gestiona los recursos de GCP.
- **Dataset**: Contenedor lógico en BigQuery que agrupa las tablas de datos de indicadores económicos.

## Requisitos

### Requisito 1: Extracción semanal de datos de la World Bank API

**User Story:** Como analista de datos, quiero que los indicadores económicos se extraigan automáticamente cada semana desde la World Bank API, para tener información actualizada sin intervención manual.

#### Criterios de Aceptación

1. WHEN Cloud_Scheduler emite el evento programado semanal, THE Cloud_Function SHALL iniciar la extracción de datos desde la World_Bank_API.
2. WHEN la Cloud_Function inicia la extracción, THE Cloud_Function SHALL realizar una solicitud HTTP GET a `https://api.worldbank.org/v2/` con los parámetros de indicador y formato JSON (`format=json`).
3. WHEN la World_Bank_API retorna datos válidos, THE Cloud_Function SHALL parsear la respuesta JSON (incluyendo la paginación) en una estructura de datos interna.
4. IF la World_Bank_API retorna un código de error HTTP (4xx o 5xx), THEN THE Cloud_Function SHALL registrar el error en Cloud Logging con el código de respuesta y el mensaje asociado.
5. IF la World_Bank_API no responde dentro de 30 segundos, THEN THE Cloud_Function SHALL reintentar la solicitud hasta 3 veces con un intervalo exponencial entre reintentos.
6. WHEN la respuesta de la World_Bank_API contiene múltiples páginas, THE Cloud_Function SHALL iterar por todas las páginas hasta obtener la totalidad de los registros.

### Requisito 2: Carga de datos en BigQuery

**User Story:** Como analista de datos, quiero que los datos extraídos de la World Bank API se carguen en BigQuery, para poder realizar consultas analíticas sobre indicadores económicos.

#### Criterios de Aceptación

1. WHEN la Cloud_Function obtiene datos válidos de la World_Bank_API, THE Cloud_Function SHALL insertar los registros en la tabla de destino del Dataset en BigQuery.
2. THE Cloud_Function SHALL validar que cada registro contenga los campos obligatorios (country, country_code, indicator, indicator_name, year, value, decimal) antes de insertarlo en BigQuery.
3. IF un registro no contiene los campos obligatorios (country, country_code, indicator, indicator_name, year, value, decimal), THEN THE Cloud_Function SHALL descartar el registro y registrar una advertencia en Cloud Logging con los detalles del registro inválido.
4. WHEN la carga se completa exitosamente, THE Cloud_Function SHALL registrar en Cloud Logging la cantidad de registros insertados y la marca de tiempo de la ejecución.
5. IF la inserción en BigQuery falla, THEN THE Cloud_Function SHALL registrar el error en Cloud Logging y propagar la excepción para indicar fallo de la ejecución.

### Requisito 3: Programación semanal con Cloud Scheduler

**User Story:** Como operador del sistema, quiero que la extracción de datos se ejecute automáticamente cada semana en un horario definido, para garantizar la regularidad de la carga de datos.

#### Criterios de Aceptación

1. THE Cloud_Scheduler SHALL ejecutar el Pipeline una vez por semana en un horario configurable definido mediante una expresión cron.
2. WHEN Cloud_Scheduler dispara la ejecución, THE Cloud_Scheduler SHALL invocar la Cloud_Function mediante un mensaje HTTP o Pub/Sub.
3. IF la Cloud_Function reporta un fallo de ejecución, THEN THE Cloud_Scheduler SHALL reintentar la ejecución según la política de reintentos configurada.

### Requisito 4: Infraestructura gestionada con Terraform

**User Story:** Como ingeniero de infraestructura, quiero que todos los recursos de GCP se gestionen con Terraform, para tener control de versiones y reproducibilidad de la infraestructura.

#### Criterios de Aceptación

1. THE Terraform SHALL definir y provisionar la Cloud_Function, el Cloud_Scheduler, el Dataset de BigQuery y la tabla de destino.
2. THE Terraform SHALL almacenar el estado remoto en un bucket de Google Cloud Storage.
3. THE Terraform SHALL parametrizar el proyecto de GCP, la región y el nombre del entorno mediante variables de entrada.
4. WHEN se ejecuta `terraform plan`, THE Terraform SHALL mostrar los cambios sin aplicar modificaciones a la infraestructura.
5. WHEN se ejecuta `terraform apply`, THE Terraform SHALL provisionar o actualizar los recursos definidos en la configuración.
6. THE Terraform SHALL asignar la etiqueta `client = "test"` a todos los recursos de GCP que soporten labels (Cloud_Function, Cloud_Scheduler, Dataset de BigQuery).
7. THE Terraform SHALL definir la etiqueta `client-test` como variable para que pueda ser modificada sin alterar el código base de la infraestructura.

### Requisito 5: Despliegue mediante Cloud Build

**User Story:** Como desarrollador, quiero que la aplicación se despliegue automáticamente mediante Cloud Build, para tener un flujo de CI/CD confiable y repetible.

#### Criterios de Aceptación

1. WHEN se realiza un push a la rama principal del repositorio, THE Cloud_Build SHALL iniciar el pipeline de construcción y despliegue.
2. THE Cloud_Build SHALL ejecutar las pruebas unitarias de la Cloud_Function antes de proceder al despliegue.
3. IF las pruebas unitarias fallan, THEN THE Cloud_Build SHALL detener el pipeline y reportar el fallo.
4. WHEN las pruebas son exitosas, THE Cloud_Build SHALL ejecutar `terraform apply` para actualizar la infraestructura y desplegar la Cloud_Function.
5. THE Cloud_Build SHALL definir los pasos de construcción en un archivo `cloudbuild.yaml` ubicado en la raíz del repositorio.

### Requisito 6: Parseo y formato de datos de indicadores económicos

**User Story:** Como desarrollador, quiero que los datos de indicadores económicos recibidos en formato JSON de la World Bank API se parseen correctamente a estructuras internas y puedan formatearse de vuelta, para garantizar la integridad de la transformación.

#### Criterios de Aceptación

1. WHEN la Cloud_Function recibe una respuesta JSON de la World_Bank_API, THE Cloud_Function SHALL parsear cada elemento del arreglo en un objeto de registro con los campos definidos en el esquema (country, country_code, indicator, indicator_name, year, value, decimal).
2. THE Cloud_Function SHALL formatear los objetos de registro de vuelta a representación JSON válida.
3. FOR ALL registros válidos, parsear el JSON y luego formatearlo de vuelta a JSON y volverlo a parsear SHALL producir un objeto equivalente al original (propiedad de round-trip).
4. IF el JSON contiene campos no definidos en el esquema, THEN THE Cloud_Function SHALL ignorar los campos desconocidos y parsear únicamente los campos definidos (country, country_code, indicator, indicator_name, year, value, decimal).
