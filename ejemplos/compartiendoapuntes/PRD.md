# PRD

## 1. Introducción

compartiendoapuntes es una aplicación web colaborativa diseñada para que estudiantes compartan apuntes y material académico en grupos de trabajo estructurados por asignaturas y temas. Permite grupos públicos y privados, integración con autenticación social y un modelo freemium con cuotas de almacenamiento. Quedan pendientes de definir los planes y precios exactos de la suscripción premium, así como las herramientas específicas de moderación de contenido para los administradores de la plataforma.

## 2. Objetivos de la aplicación

- Centralizar el intercambio de material académico entre estudiantes en una plataforma web única.
- Proporcionar una organización jerárquica de contenidos por asignaturas y carpetas temáticas dentro de cada grupo.
- Permitir la gestión de accesos mediante grupos privados (por enlace o ID y contraseña) y públicos accesibles por buscador.
- Implementar un modelo freemium de almacenamiento limitando las cuentas gratuitas a 1 GB y ofreciendo ampliación premium.

## 3. Casos de uso

| Identificador | Nombre | Actor | Descripción |
|---|---|---|---|
| CU-01 | Autenticación de usuarios | Usuario visitante | El usuario se registra o inicia sesión en la plataforma usando correo y contraseña o proveedores externos como Google y GitHub. |
| CU-02 | Creación y configuración de grupos | Usuario registrado | El usuario crea un grupo de estudio definiendo su visibilidad (público o privado por enlace/credenciales) y adquiriendo el rol de administrador del mismo. |
| CU-03 | Subida y organización de apuntes | Miembro del grupo | Un miembro del grupo crea carpetas temáticas dentro de una asignatura y sube archivos de apuntes respetando los límites de formato y tamaño. |
| CU-04 | Gestión de archivos subidos | Autor del archivo o Administrador de la aplicación | El usuario que subió el documento o un administrador general de la plataforma modifica o elimina el archivo correspondiente. |

## 4. Historias de usuario

### HU-01. Inicio de sesión flexible

**Caso de uso asociado:** CU-01.

Como usuario estudiante, quiero iniciar sesión con mi correo o mediante Google/GitHub, para acceder rápidamente a la plataforma sin crear credenciales adicionales.

**Criterios de aceptación**

- El sistema permite el registro e inicio de sesión con correo electrónico y contraseña.
- Se ofrecen botones funcionales de autenticación federada con Google y GitHub.
- Al autenticarse correctamente, el usuario accede a su panel principal de grupos.

### HU-02. Creación de grupo público o privado

**Caso de uso asociado:** CU-02.

Como usuario registrado, quiero crear grupos públicos o privados con enlace o ID/contraseña, para controlar quién puede acceder al material de estudio.

**Criterios de aceptación**

- El creador del grupo puede marcar el grupo como público o privado.
- Si el grupo es privado, se genera un enlace de invitación y opcionalmente un par de ID y contraseña de acceso.
- El creador del grupo obtiene permisos de administración sobre dicho grupo.

### HU-03. Búsqueda y unión a grupos públicos

**Caso de uso asociado:** CU-02.

Como estudiante registrado, quiero buscar grupos públicos desde un directorio, para unirme y compartir recursos de mi interés.

**Criterios de aceptación**

- Existe un buscador en la plataforma que indexa únicamente grupos marcados como públicos.
- Un usuario registrado puede unirse a un grupo público directamente desde los resultados de búsqueda.

### HU-04. Subida de apuntes a carpetas

**Caso de uso asociado:** CU-03.

Como miembro de un grupo, quiero subir archivos dentro de carpetas organizadas por temas y asignaturas, para compartirlos con mis compañeros respetando los límites de mi cuenta.

**Criterios de aceptación**

- Los archivos se organizan dentro de asignaturas y carpetas temáticas.
- El sistema rechaza la subida de archivos de formato de vídeo.
- El sistema valida que ningún archivo individual supere los 100 MB.
- Los usuarios con plan gratuito no pueden exceder 1 GB de almacenamiento total acumulado.

### HU-05. Control de modificación y borrado de archivos

**Caso de uso asociado:** CU-04.

Como autor de un archivo, quiero modificar o eliminar mis documentos subidos, para corregir errores o retirar material obsoleto sin que otros miembros lo alteren.

**Criterios de aceptación**

- Los miembros regulares del grupo no pueden editar ni eliminar archivos subidos por otros usuarios.
- El autor original del archivo dispone de las opciones para modificar y borrar su archivo.
- Los administradores globales de la aplicación cuentan con permisos para eliminar cualquier archivo en la plataforma.
