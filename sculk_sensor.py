import discord
import json
import asyncio
from datetime import datetime, date
from time import time

logging_channel_id = 1145165620082638928
logging_channel = None
support_server_id = 1101249440230154300
support_server_obj = None
target_server_obj = None
managed_role_obj = None
staff_role_obj = None

def log(msg,alert=False):
	msg = str(msg).strip()
	print(date.today(), datetime.now().strftime("| %H:%M:%S |"), msg)
	try:
		if logging_channel is not None and not bot.is_closed():
			full_msg = f"<t:{int(time())}:R> `{msg}`"
			if alert:
				full_msg += f" (<@{ownerid}>)"
			asyncio.create_task(logging_channel.send(full_msg))
	except Exception as e:
		print(date.today(), datetime.now().strftime("| %H:%M:%S |"), f"Could not log previous message: {e}")

# magic spell that gets the bot running
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

intents = discord.Intents.default()
intents.message_content = True

bot = discord.Bot(status=discord.Status.dnd,intents=intents)

log("Loading token")
token_file = open('token.json')
token_file_data = json.load(token_file)
ownerid = token_file_data["owner_id"]
token = token_file_data["token"]
token_file.close()
del token_file_data

log("Loading settings")
settings_file = open('settings.json')
settings_file_data = json.load(settings_file)
bridge_channel = settings_file_data["bridge_channel"]
bridge_user = settings_file_data["bridge_user"]
target_server_id = settings_file_data["server"]
managed_role_id = settings_file_data["role"]
staff_role_id = settings_file_data["staff_role"]
settings_file.close()
del settings_file_data

log("Loading data")
user_index = {}
minecraft_timestamps = {}
try:
	with open('data.json') as f:
		data = json.load(f)
		user_index = data.get("user_index",{})
		minecraft_timestamps = data.get("minecraft_timestamps",{})
except:
	pass

def save_data():
	with open('data.json','w') as f:
		json.dump({"user_index":user_index,"minecraft_timestamps":minecraft_timestamps},f)
	log(f"Data saved ({len(user_index)} associated users, {len(minecraft_timestamps)} seen users)")

def seen_users() -> list[str]:
	return sorted(list(minecraft_timestamps.keys()))

def associated_users() -> list[str]:
	return sorted(list(user_index.keys()))

def all_users() -> list[str]:
	seen = set(seen_users())
	associated = set(associated_users())
	all = seen.union(associated)
	return sorted(list(all))

def escape_formatting(input: str) -> str:
	formatting_chars = "_*#-"
	for char in formatting_chars:
		input = input.replace(char,f"\{char}")
	return input

@bot.event
async def on_ready():
	try:
		global support_server_obj
		support_server_obj = await bot.fetch_guild(support_server_id)
		log(f"Support server found: {support_server_obj.name} ({support_server_obj.id})")
	except Exception as e:
		log(f"Support server could not be found: {e}")
		support_server_obj = None

	try:
		global logging_channel
		logging_channel = await bot.fetch_channel(logging_channel_id)
		log(f"Hello logging channel!: {logging_channel.name} ({logging_channel.id})")
	except Exception as e:
		log(f"Logging channel could not be found: {e}")
		logging_channel = None

	try:
		global target_server_obj
		target_server_obj = await bot.fetch_guild(target_server_id)
		log(f"Target server found: {target_server_obj.name} ({target_server_obj.id})")
	except Exception as e:
		log(f"Target server could not be found: {e}")
		target_server_obj = None

	try:
		global managed_role_obj
		managed_role_obj = await target_server_obj.fetch_role(managed_role_id)
		log(f"Managed role found: {managed_role_obj.name} ({managed_role_obj.id})")
	except Exception as e:
		log(f"Managed role could not be found: {e}")
		managed_role_obj = None

	try:
		global staff_role_obj
		staff_role_obj = await target_server_obj.fetch_role(staff_role_id)
		log(f"Staff role found: {staff_role_obj.name} ({staff_role_obj.id})")
	except Exception as e:
		log(f"Staff role could not be found: {e}")
		staff_role_obj = None
	
	await bot.change_presence(status=discord.Status.online)
	log(f"{bot.user} is ready and online in {len(bot.guilds)} guilds!")

	asyncio.create_task(role_manager())

@bot.event
async def on_application_command(ctx):
	args = []
	if ctx.selected_options is not None:
		for argument in ctx.selected_options:
			args.append(f"{argument['name']}:{argument['value']}")
	args = ' '.join(args)
	if len(args) > 0:
		log(f"/{ctx.command.qualified_name} {args}")
	else:
		log(f"/{ctx.command.qualified_name}")

@bot.event
async def on_application_command_error(ctx: discord.ApplicationContext, e):
	await ctx.channel.send(f"⚠️ A command from {ctx.author.mention} could not be fulfilled due to the following error:\n`{e}`\n-# This error has been logged and reported to the developer. If this continues, please tell Lulu.")
	log(f"Uncaught exception thrown: {e}",alert=True)
	raise e

@bot.event
async def on_message(message: discord.Message):
	if message.author.id == bridge_user and message.channel.id == bridge_channel:
		if ":" in message.content:
			# ignore chat messages
			return
		words = message.content.split(" ")

		if words[-1] == "joined" or words[-1] == "left":
			# only handle usernames as a lowercase
			username = words[0].lower()

			if username == "server":
				# system messages get skipped
				return

			minecraft_timestamps[username] = time()
			save_data()
			#print(minecraft_timestamps)

ROLE_INTERVAL = 86400 # 1 day
TIME_THRESHOLD = 7776000 # 3 months
role_loop_started = False

async def update_roles() -> int:
	updates_done = 0
	for m_user in minecraft_timestamps:
		try:
			d_user = user_index.get(m_user,None)
			if d_user is None:
				#print("Skipped", m_user, "(No associated user)")
				continue
			timestamp = minecraft_timestamps.get(m_user,0)
			time_difference = time() - timestamp
			member = None
			try:
				member = await target_server_obj.fetch_member(d_user)
			except Exception as e:
				#print("Skipped", m_user, "(Associated user could not be found on server)")
				continue

			if time_difference <= TIME_THRESHOLD:
				if managed_role_obj not in member.roles:
					await member.add_roles(managed_role_obj)
					log(f"Added role to {member.name}")
					updates_done += 1
			else:
				if managed_role_obj in member.roles:
					await member.remove_roles(managed_role_obj)
					log(f"Removed role from {member.name}")
					updates_done += 1
		except Exception as e:
			log(f"Error managing role for {m_user}/{d_user}: {e}",True)
	return updates_done

async def role_manager():
	global role_loop_started
	if role_loop_started:
		log("Role manager loop is already running.")
		return
	else:
		role_loop_started = True

	while True:
		await update_roles()
		await asyncio.sleep(ROLE_INTERVAL)

# returns True if not staff, False if staff
async def authority_check(ctx) -> bool:
	if ctx.author.id == ownerid:
		return False

	try:
		member = await target_server_obj.fetch_member(ctx.author.id)
		if staff_role_obj in member.roles:
			return False
		else:
			await ctx.respond("You may not use this command.",ephemeral=True)
			return True
	except:
		await ctx.respond("You may not use this command.",ephemeral=True)
		return True

@bot.command(description="Shuts down the bot. Will not work unless you own the bot.")
async def shutdown(ctx):
	if ctx.author.id == ownerid:
		log(f"Shutdown request accepted ({ctx.author.id})")
		await ctx.defer()
		save_data()
		await bot.change_presence(status=discord.Status.offline)
		await ctx.respond(f"Restarting.")
		await bot.close()
	else:
		log(f"Shutdown request denied ({ctx.author.id})")
		await ctx.respond(f"Only <@{ownerid}> may use this command.",ephemeral=True)

async def associate_autocomp(ctx) -> list[str]:
	seen = set(seen_users())
	associated = set(associated_users())
	return sorted(list(seen.difference(associated)))

@bot.command(description="Associates a minecraft username with a Discord user.")
async def associate(ctx,
                    discord_user: discord.Option(discord.Member,"The Discord user to associate",required=True),
					minecraft_username: discord.Option(str,"The Minecraft username to associate",min_length=3,required=True,autocomplete=discord.utils.basic_autocomplete(associate_autocomp))):

	if await authority_check(ctx):
		return
	
	minecraft_username = minecraft_username.lower()
	member_id = discord_user.id
	user_index[minecraft_username] = member_id
	await ctx.respond(f"Associated **{discord_user.name}** ({discord_user.id}) with Minecraft username `{minecraft_username}`.")
	save_data()
	await update_roles()

async def disassociate_autocomp(ctx) -> list[str]:
	return associated_users()

@bot.command(description="Remove an associated Minecraft username from the list.")
async def disassociate(ctx,
                    minecraft_username: discord.Option(str,"The Minecraft username to associate",min_length=3,required=True,autocomplete=discord.utils.basic_autocomplete(disassociate_autocomp))):

	if await authority_check(ctx):
		return
	
	minecraft_username = minecraft_username.lower()
	existing_user = user_index.get(minecraft_username,None)
	del user_index[minecraft_username]
	await ctx.respond(f"Disassociated `{minecraft_username}` from any associated Discord user.")
	save_data()
	if existing_user:
		member = None
		try:
			member = await target_server_obj.fetch_member(existing_user)
		except Exception as e:
			return
		if member and managed_role_obj in member.roles:
			await member.remove_roles(managed_role_obj)
			log(f"Removed role from {member.name}")

async def unsee_autocomp(ctx) -> list[str]:
	return seen_users()

@bot.command(description="Clear a user's last seen time.")
async def unsee(ctx,
                    minecraft_username: discord.Option(str,"The Minecraft username to associate",min_length=3,required=True,autocomplete=discord.utils.basic_autocomplete(unsee_autocomp))):
	
	if await authority_check(ctx):
		return
	
	minecraft_username = minecraft_username.lower()
	del minecraft_timestamps[minecraft_username]
	await ctx.respond(f"Cleared last seen time for `{minecraft_username}`.")
	save_data()
	await update_roles()

@bot.command(description="Display a list of all associated users and their last activity.")
async def activity_list(ctx):

	if await authority_check(ctx):
		return

	await ctx.defer()

	class ListPager(discord.ui.View):
		pages = []
		current_page = 0
		def __init__(self,pages):
			super().__init__(timeout=60,disable_on_timeout=True)
			self.pages = pages
			self.current_page = 0
		@discord.ui.button(emoji="⬅️",disabled=True)
		async def backwards(self,button,interaction):
			self.enable_all_items()
			self.current_page = self.current_page - 1
			if self.current_page <= 0:
				button.disabled = True
			await interaction.response.edit_message(embed=self.pages[self.current_page],view=self)
		@discord.ui.button(emoji="➡️")
		async def forwards(self,button,interaction):
			self.enable_all_items()
			self.current_page = self.current_page + 1
			if self.current_page >= len(self.pages) - 1:
				button.disabled = True
			await interaction.response.edit_message(embed=self.pages[self.current_page],view=self)

	pages = []
	current_page = discord.Embed()
	max_users_per_page = 10
	users_added = 0
	
	for user in all_users():
		timestamp = minecraft_timestamps.get(user,0)
		discord_id = user_index.get(user,None)
		member_string = None
		member = None
		if discord_id is None:
			member_string = "-# *This username is not associated with a Discord user.*"
		else:
			try:
				member = await target_server_obj.fetch_member(discord_id)
			except Exception as e:
				pass

			member_name = "Unknown Discord User" if member is None else member.mention
			member_string = f"{member_name} ({discord_id})"

		timestamp_string = None
		if timestamp <= 0:
			timestamp_string = "-# *This user has not been seen on the server.*"
		else:
			timestamp_string = f"Last seen <t:{int(timestamp)}:R>"

		active_string = None
		if member:
			if managed_role_obj in member.roles:
				active_string = "-# Active ✅"
			else:
				active_string = "-# Inactive ❌"
		else:
			active_string = "-# No user ⁉️"

		display_user = escape_formatting(user)
		current_page.add_field(name=display_user,value=f"{member_string}\n{timestamp_string}\n{active_string}",inline=False)
		users_added = users_added + 1

		if users_added >= max_users_per_page:
			pages.append(current_page)
			current_page = discord.Embed()
			users_added = 0

	# include last page if we added anyone to it
	if users_added > 0:
		pages.append(current_page)

	for i in range(len(pages)):
		pages[i].set_footer(text=f"Page {i+1} of {len(pages)}")
		pages[i].color = discord.Color.from_rgb(18, 99, 108)

	if len(pages) > 1:
		pager = ListPager(pages)
		await ctx.respond(embed=pages[0],view=pager)
	elif len(pages) == 1:
		await ctx.respond(embed=pages[0])
	else:
		await ctx.respond("No users are tracked yet!")

log("Starting bot session")
bot.run(token)